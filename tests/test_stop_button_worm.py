"""Tests for the <=50ms AI stop-button controller, RBAC matrix, and 36-month WORM audit store."""

from __future__ import annotations

import concurrent.futures
import http.client
import importlib.util
import json
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
APP_DIR = REPO_ROOT / "app" / "ai-stop-audit"
AUDIT_SCHEMA_PATH = REPO_ROOT / "contracts" / "audit-worm-v1.json"


def _load_stop_audit_package():
    pkg_name = "_stop_audit_pkg"
    if pkg_name in sys.modules:
        return sys.modules[pkg_name]
    spec = importlib.util.spec_from_file_location(
        pkg_name,
        APP_DIR / "__init__.py",
        submodule_search_locations=[str(APP_DIR)],
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[pkg_name] = module
    spec.loader.exec_module(module)
    return module


_stop_audit_pkg = _load_stop_audit_package()
AuthenticationError = _stop_audit_pkg.AuthenticationError
AuthorizationError = _stop_audit_pkg.AuthorizationError
CallerIdentity = _stop_audit_pkg.CallerIdentity
StopButtonController = _stop_audit_pkg.StopButtonController
TokenManager = _stop_audit_pkg.TokenManager
StopAuditApp = _stop_audit_pkg.StopAuditApp
create_http_server = _stop_audit_pkg.create_http_server
AuditValidationError = _stop_audit_pkg.AuditValidationError
PiiViolationError = _stop_audit_pkg.PiiViolationError
WormAuditStore = _stop_audit_pkg.WormAuditStore
WormImmutabilityError = _stop_audit_pkg.WormImmutabilityError
compute_retention_until_utc = _stop_audit_pkg.compute_retention_until_utc
hash_prompt = _stop_audit_pkg.hash_prompt


def _http_request(
    url: str,
    method: str = "GET",
    payload: dict | None = None,
    raw_body: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict]:
    from urllib.parse import urlparse

    parsed = urlparse(url)
    body = raw_body
    req_headers = dict(headers or {})
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    path_with_query = parsed.path + (f"?{parsed.query}" if parsed.query else "")
    conn = http.client.HTTPConnection(parsed.hostname or "127.0.0.1", parsed.port or 80, timeout=5.0)
    try:
        conn.request(method, path_with_query, body=body, headers=req_headers)
        resp = conn.getresponse()
        data = resp.read().decode("utf-8")
        return resp.status, json.loads(data)
    finally:
        conn.close()


def _make_valid_audit_record(
    audit_id: str = "aud-20261207-001",
    ts_utc: str = "2026-12-07T09:40:00.240Z",
    retention_until_utc: str | None = None,
    actor_role: str = "INSTRUCTOR_SAFETY_MODERATOR",
    opaque_session_token: str = "tok_mod_9001",
    event_kind: str = "AI_STOP_BUTTON_TOGGLE",
    raw_pii_present: bool = False,
    retention_months: int = 36,
) -> dict:
    if retention_until_utc is None:
        retention_until_utc = compute_retention_until_utc(ts_utc, months=36)
    return {
        "schema_version": "v1",
        "audit_id": audit_id,
        "ts_utc": ts_utc,
        "actor_role": actor_role,
        "opaque_session_token": opaque_session_token,
        "event_kind": event_kind,
        "prompt_sha256": hash_prompt("Emergency halt drill for cohort safety"),
        "model_route": "STATIC_HINT",
        "model_armor_verdict": "BYPASSED_STOP",
        "circuit_breaker_state": "CLOSED",
        "stop_button_state": "HALTED",
        "tokens": {"input": 0, "output": 0, "reasoning": 0, "cache_hit": False},
        "cost_step_usd": 0.0,
        "raw_pii_present": raw_pii_present,
        "retention_months": retention_months,
        "retention_until_utc": retention_until_utc,
    }


def test_moderator_mfa_stop_button_toggle_and_broadcast_within_50ms() -> None:
    controller = StopButtonController()
    received_events: list[tuple[str, str]] = []
    controller.subscribe(lambda snap: received_events.append((snap.state, snap.mode)))

    mod = CallerIdentity(
        actor_role="INSTRUCTOR_SAFETY_MODERATOR",
        opaque_session_token="tok_mod_01",
        mfa_verified=True,
    )

    halt_receipt = controller.toggle(
        caller=mod,
        state="HALTED",
        mode="static_hint",
        reason="Safety drill halt",
    )
    assert halt_receipt.state == "HALTED"
    assert halt_receipt.mode == "static_hint"
    assert 0.0 <= halt_receipt.propagation_ms <= 50.0
    assert controller.snapshot.state == "HALTED"
    assert controller.is_halted() is True

    vllm_receipt = controller.toggle(
        caller=mod,
        state="HALTED",
        mode="local_vllm",
        reason="Switch fallback to sovereign vLLM",
    )
    assert vllm_receipt.state == "HALTED"
    assert vllm_receipt.mode == "local_vllm"
    assert 0.0 <= vllm_receipt.propagation_ms <= 50.0

    resume_receipt = controller.toggle(
        caller=mod,
        state="ACTIVE",
        mode="static_hint",
        reason="Safety verified, resume primary routing",
    )
    assert resume_receipt.state == "ACTIVE"
    assert 0.0 <= resume_receipt.propagation_ms <= 50.0
    assert controller.is_halted() is False
    assert received_events == [
        ("HALTED", "static_hint"),
        ("HALTED", "local_vllm"),
        ("ACTIVE", "static_hint"),
    ]


def test_concurrent_32_workers_zero_post_halt_cloud_dispatches_and_uninterrupted_paper_trades() -> None:
    controller = StopButtonController()
    mod = CallerIdentity(
        actor_role="INSTRUCTOR_SAFETY_MODERATOR",
        opaque_session_token="tok_mod_load",
        mfa_verified=True,
    )

    halt_complete_ns: list[int] = []
    post_halt_cloud_dispatches: list[int] = []
    fallback_routes: list[str] = []
    paper_trade_fills: list[int] = []
    counter_lock = threading.Lock()
    stop_workers = threading.Event()
    workers_ready = threading.Barrier(33)

    def ai_worker(worker_id: int) -> None:
        workers_ready.wait(timeout=5.0)
        while not stop_workers.is_set():
            decision = controller.evaluate_ai_dispatch()
            with counter_lock:
                if decision.allow_cloud_ai:
                    if halt_complete_ns and decision.decided_at_ns > halt_complete_ns[0]:
                        post_halt_cloud_dispatches.append(worker_id)
                else:
                    fallback_routes.append(decision.fallback_route)
            time.sleep(0.0005)

    def paper_worker() -> None:
        while not stop_workers.is_set():
            ok = controller.dispatch_paper_trade()
            if ok:
                with counter_lock:
                    paper_trade_fills.append(1)
            time.sleep(0.0005)

    with concurrent.futures.ThreadPoolExecutor(max_workers=36) as pool:
        ai_futures = [pool.submit(ai_worker, idx) for idx in range(32)]
        paper_futures = [pool.submit(paper_worker) for _ in range(4)]

        workers_ready.wait(timeout=5.0)
        time.sleep(0.02)

        receipt = controller.toggle(
            caller=mod,
            state="HALTED",
            mode="local_vllm",
            reason="Load-test emergency halt",
        )
        with counter_lock:
            halt_complete_ns.append(time.perf_counter_ns())

        time.sleep(0.04)
        stop_workers.set()
        for fut in ai_futures + paper_futures:
            fut.result(timeout=5.0)

    assert receipt.propagation_ms <= 50.0
    assert len(post_halt_cloud_dispatches) == 0
    assert len(fallback_routes) > 0
    assert all(route == "ONPREM_VLLM" for route in fallback_routes)
    assert len(paper_trade_fills) > 20


def test_four_role_default_deny_matrix_http_and_controller(tmp_path: Path) -> None:
    store = WormAuditStore(schema_path=AUDIT_SCHEMA_PATH, storage_path=tmp_path / "worm.jsonl")
    controller = StopButtonController()
    token_mgr = TokenManager(secret_key=b"unit-test-hmac-key-32-bytes-min!")
    app = StopAuditApp(controller=controller, audit_store=store, token_manager=token_mgr)
    server = create_http_server(app, host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base = f"http://127.0.0.1:{port}"
        status, health = _http_request(f"{base}/api/v1/healthz")
        assert status == 200
        assert health == {"status": "ok", "service": "ai-stop-audit"}

        payload = {"state": "HALTED", "mode": "static_hint", "reason": "Unauthorized probe"}

        # 1. Unauthenticated / invalid / tampered bearer tokens -> 401
        for bad_headers in (
            {},
            {"Authorization": "Basic abc123"},
            {"Authorization": "Bearer not-a-valid-token"},
        ):
            code, _ = _http_request(f"{base}/api/v1/admin/ai-stop", method="POST", payload=payload, headers=bad_headers)
            assert code == 401
            code_audit, _ = _http_request(f"{base}/api/v1/admin/audit", method="GET", headers=bad_headers)
            assert code_audit == 401

        # 2. Denied roles & non-MFA moderator -> 403 on POST /api/v1/admin/ai-stop
        denied_identities = [
            ("PUBLIC_RETAIL_LEARNER", "tok_retail_01", False),
            ("INSTITUTIONAL_COHORT_LEARNER", "tok_cohort_01", False),
            ("PLATFORM_SRE_OPERATOR", "tok_sre_01", True),
            ("INSTRUCTOR_SAFETY_MODERATOR", "tok_mod_nomfa", False),
        ]
        for role, tok, mfa in denied_identities:
            bearer = token_mgr.issue_token(role=role, opaque_session_token=tok, mfa_verified=mfa)
            code, _ = _http_request(
                f"{base}/api/v1/admin/ai-stop",
                method="POST",
                payload=payload,
                headers={"Authorization": f"Bearer {bearer}"},
            )
            assert code == 403, f"Expected 403 for role={role}, mfa={mfa}"

        # Learners also get 403 on GET /api/v1/admin/audit
        for role, tok in (
            ("PUBLIC_RETAIL_LEARNER", "tok_retail_01"),
            ("INSTITUTIONAL_COHORT_LEARNER", "tok_cohort_01"),
        ):
            bearer = token_mgr.issue_token(role=role, opaque_session_token=tok, mfa_verified=False)
            code, _ = _http_request(
                f"{base}/api/v1/admin/audit",
                method="GET",
                headers={"Authorization": f"Bearer {bearer}"},
            )
            assert code == 403

        # 3. Authorized MFA-verified INSTRUCTOR_SAFETY_MODERATOR -> 200 OK + audit entry created
        mod_bearer = token_mgr.issue_token(
            role="INSTRUCTOR_SAFETY_MODERATOR",
            opaque_session_token="tok_mod_mfa_ok",
            mfa_verified=True,
        )
        code, receipt = _http_request(
            f"{base}/api/v1/admin/ai-stop",
            method="POST",
            payload={"state": "HALTED", "mode": "static_hint", "reason": "Authorized MFA halt"},
            headers={"Authorization": f"Bearer {mod_bearer}"},
        )
        assert code == 200
        assert receipt["state"] == "HALTED"
        assert receipt["mode"] == "static_hint"
        assert receipt["propagation_ms"] <= 50.0
        assert receipt["audit_id"].startswith("aud-")

        # 4. Authorized audit read by MFA moderator and SRE operator -> 200 OK
        for role, tok, mfa in (
            ("INSTRUCTOR_SAFETY_MODERATOR", "tok_mod_mfa_ok", True),
            ("PLATFORM_SRE_OPERATOR", "tok_sre_01", True),
        ):
            bearer = token_mgr.issue_token(role=role, opaque_session_token=tok, mfa_verified=mfa)
            code, audit_resp = _http_request(
                f"{base}/api/v1/admin/audit?limit=10",
                method="GET",
                headers={"Authorization": f"Bearer {bearer}"},
            )
            assert code == 200
            assert audit_resp["chain_valid"] is True
            assert len(audit_resp["entries"]) == 1
            assert audit_resp["entries"][0]["record"]["event_kind"] == "AI_STOP_BUTTON_TOGGLE"
            assert audit_resp["entries"][0]["record"]["retention_months"] == 36

        # Controller direct enforcement checks
        with pytest.raises(AuthenticationError):
            controller.toggle(
                caller=CallerIdentity(actor_role="INSTRUCTOR_SAFETY_MODERATOR", opaque_session_token="", mfa_verified=True, authenticated=False),
                state="ACTIVE",
                mode="static_hint",
                reason="Missing auth",
            )
        with pytest.raises(AuthorizationError):
            controller.toggle(
                caller=CallerIdentity(actor_role="PLATFORM_SRE_OPERATOR", opaque_session_token="tok_sre", mfa_verified=True),
                state="ACTIVE",
                mode="static_hint",
                reason="Wrong role",
            )
    finally:
        server.shutdown()
        server.server_close()


def test_worm_audit_hash_chain_36_month_immutability_and_tamper_detection(tmp_path: Path) -> None:
    log_path = tmp_path / "worm_audit.jsonl"
    store = WormAuditStore(schema_path=AUDIT_SCHEMA_PATH, storage_path=log_path)
    schema = json.loads(AUDIT_SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)

    rec1 = _make_valid_audit_record(audit_id="aud-20261207-001", ts_utc="2026-12-07T09:40:00.240Z")
    rec2 = _make_valid_audit_record(
        audit_id="aud-20261207-002",
        ts_utc="2026-12-07T09:41:00.240Z",
        event_kind="AI_TUTOR_TURN",
    )
    validator.validate(rec1)
    validator.validate(rec2)

    env1 = store.append(rec1)
    env2 = store.append(rec2)
    assert env1.prev_hash == "0" * 64
    assert env2.prev_hash == env1.chain_hash
    assert env1.chain_hash != env2.chain_hash
    assert store.verify_chain() is True

    # Reload from disk preserves hash chain
    reloaded = WormAuditStore(schema_path=AUDIT_SCHEMA_PATH, storage_path=log_path)
    assert reloaded.verify_chain() is True
    assert len(reloaded.list_entries()) == 2

    # Updates are unconditionally rejected
    with pytest.raises(WormImmutabilityError):
        reloaded.update("aud-20261207-001", {"stop_button_state": "ACTIVE"})

    # Premature deletion before 36 months is rejected
    before_36_months = datetime(2029, 12, 6, 23, 59, 59, tzinfo=timezone.utc)
    with pytest.raises(WormImmutabilityError):
        reloaded.delete("aud-20261207-001", now_utc=before_36_months)

    # Deletion strictly after 36-month retention window is permitted
    after_36_months = datetime(2029, 12, 7, 10, 0, 0, tzinfo=timezone.utc)
    purged = reloaded.delete("aud-20261207-001", now_utc=after_36_months)
    assert purged is True

    # Tamper detection on disk
    lines = log_path.read_text(encoding="utf-8").splitlines()
    tampered = json.loads(lines[0])
    tampered["record"]["cost_step_usd"] = 0.0025
    lines[0] = json.dumps(tampered)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tampered_store = WormAuditStore(schema_path=AUDIT_SCHEMA_PATH, storage_path=log_path)
    with pytest.raises(WormImmutabilityError):
        tampered_store.verify_chain()


def test_worm_audit_rejects_raw_pii_and_invalid_retention(tmp_path: Path) -> None:
    store = WormAuditStore(schema_path=AUDIT_SCHEMA_PATH, storage_path=tmp_path / "pii_guard.jsonl")

    # 1. raw_pii_present=True rejected
    with pytest.raises((PiiViolationError, AuditValidationError)):
        store.append(_make_valid_audit_record(raw_pii_present=True))

    # 2. Email, SSN, national ID, Bearer token, and forbidden student_name key rejected
    bad_payloads = [
        _make_valid_audit_record(opaque_session_token="tok_alice@university.edu"),
        _make_valid_audit_record(audit_id="aud-123-45-6789"),
        _make_valid_audit_record(audit_id="aud-NID-99887766"),
        _make_valid_audit_record(opaque_session_token="tok_Bearer_eyJhbGciOiJIUzI1NiJ9"),
        dict(_make_valid_audit_record(), student_name="Alice Learner"),
    ]
    for bad in bad_payloads:
        with pytest.raises(PiiViolationError):
            store.append(bad)

    # 3. Retention < 36 months or retention_until_utc < ts + 36 months rejected
    with pytest.raises(AuditValidationError):
        store.append(_make_valid_audit_record(retention_months=12))

    short_until = (datetime(2026, 12, 7, 9, 40, 0, tzinfo=timezone.utc) + timedelta(days=365)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    with pytest.raises(AuditValidationError):
        store.append(_make_valid_audit_record(retention_until_utc=short_until))

    assert len(store.list_entries()) == 0


def test_http_request_bounds_and_validation(tmp_path: Path) -> None:
    store = WormAuditStore(schema_path=AUDIT_SCHEMA_PATH, storage_path=tmp_path / "bounds.jsonl")
    controller = StopButtonController()
    token_mgr = TokenManager(secret_key=b"unit-test-hmac-key-32-bytes-min!")
    app = StopAuditApp(controller=controller, audit_store=store, token_manager=token_mgr)
    server = create_http_server(app, host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base = f"http://127.0.0.1:{port}"
        mod_bearer = token_mgr.issue_token(
            role="INSTRUCTOR_SAFETY_MODERATOR",
            opaque_session_token="tok_mod_bounds",
            mfa_verified=True,
        )
        headers = {"Authorization": f"Bearer {mod_bearer}", "Content-Type": "application/json"}

        # Oversized payload (> 64 KB) -> 413
        oversized = json.dumps({"state": "HALTED", "mode": "static_hint", "reason": "x" * 70000}).encode("utf-8")
        code, _ = _http_request(f"{base}/api/v1/admin/ai-stop", method="POST", raw_body=oversized, headers=headers)
        assert code == 413

        # Invalid limit (> 100) on /api/v1/admin/audit -> 400
        code, _ = _http_request(f"{base}/api/v1/admin/audit?limit=101", method="GET", headers=headers)
        assert code == 400

        # Invalid enum / empty reason -> 400
        code, _ = _http_request(
            f"{base}/api/v1/admin/ai-stop",
            method="POST",
            payload={"state": "INVALID", "mode": "static_hint", "reason": ""},
            headers=headers,
        )
        assert code == 400
    finally:
        server.shutdown()
        server.server_close()
