"""Contract, schema, and deterministic arena simulator tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACTS_DIR = REPO_ROOT / "contracts"
SIM_SCRIPT = REPO_ROOT / "tools" / "sim" / "arena_sim.py"

EXPECTED_TICKERS = ["VRTX-SIM", "SOLR-SIM", "ACME"]
EXPECTED_ROUTES = {
    "/api/v1/healthz": ["get"],
    "/api/v1/readyz": ["get"],
    "/api/v1/orders": ["post"],
    "/api/v1/orders/{id}": ["delete"],
    "/api/v1/portfolios/{id}": ["get"],
    "/api/v1/leaderboards/{cohort}": ["get"],
    "/api/v1/tutor/ask": ["post"],
    "/api/v1/me/export": ["get"],
    "/api/v1/me": ["delete"],
    "/api/v1/admin/hitl/{id}/decision": ["post"],
    "/api/v1/admin/ai-stop": ["post"],
    "/api/v1/courses": ["get"],
}


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _resolve_param(spec: dict, param: dict) -> dict:
    ref = param.get("$ref")
    if not ref:
        return param
    prefix = "#/components/parameters/"
    assert ref.startswith(prefix), f"Unexpected parameter ref: {ref}"
    return spec["components"]["parameters"][ref[len(prefix) :]]


def test_openapi_routes_security_and_bounds() -> None:
    spec_path = CONTRACTS_DIR / "openapi-v1.yaml"
    assert spec_path.is_file(), f"Missing {spec_path}"
    spec = _load_yaml(spec_path)

    assert spec["openapi"] == "3.1.0"
    paths = spec["paths"]
    for route, methods in EXPECTED_ROUTES.items():
        assert route in paths, f"Missing OpenAPI route: {route}"
        for method in methods:
            assert method in paths[route], f"Missing method {method} on {route}"

    # Verify zero real-money, custody, or payment routes
    forbidden_route_words = ("payment", "stripe", "checkout", "custody", "iban", "wire", "deposit", "withdraw")
    for route in paths:
        lower = route.lower()
        assert not any(word in lower for word in forbidden_route_words), f"Real-money route forbidden: {route}"

    # Verify 4-role RBAC securitySchemes
    schemes = spec["components"]["securitySchemes"]
    assert len(schemes) >= 4
    for required_scheme in ("RetailSessionAuth", "CohortTokenAuth", "ModeratorOidcMfaAuth", "PlatformWifAuth"):
        assert required_scheme in schemes

    # Verify Idempotency-Key required on POST /api/v1/orders and DELETE /api/v1/orders/{id}
    for route, method in (("/api/v1/orders", "post"), ("/api/v1/orders/{id}", "delete")):
        op = paths[route][method]
        params = [_resolve_param(spec, p) for p in op.get("parameters", [])]
        idem = [p for p in params if p.get("name") == "Idempotency-Key" and p.get("in") == "header"]
        assert idem and idem[0].get("required") is True, f"Idempotency-Key must be required on {method.upper()} {route}"
        assert "409" in op["responses"], f"409 conflict response required on {method.upper()} {route}"

    # Verify limit <= 100 on paginated/bounded endpoints
    for route in ("/api/v1/portfolios/{id}", "/api/v1/leaderboards/{cohort}", "/api/v1/courses"):
        params = [_resolve_param(spec, p) for p in paths[route]["get"].get("parameters", [])]
        limit_param = [p for p in params if p.get("name") == "limit"]
        assert limit_param, f"Missing limit parameter on {route}"
        assert limit_param[0]["schema"]["maximum"] == 100

    # Verify <= 64 KB payload bound and synthetic tickers enum
    schemas = spec["components"]["schemas"]
    assert schemas["TickerSymbol"]["enum"] == EXPECTED_TICKERS
    assert schemas["OrderCreateRequest"]["x-max-payload-bytes"] <= 65536
    assert schemas["TutorAskRequest"]["x-max-payload-bytes"] <= 65536


def test_arena_stream_schema_validation() -> None:
    schema_path = CONTRACTS_DIR / "arena-stream-v1.json"
    schema = _load_json(schema_path)
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)

    valid_frame = {
        "schema_version": "v1",
        "stream_type": "ticker_and_rank_delta",
        "seq_id": 204891,
        "arena": "VRTX-SIM",
        "ticker": "VRTX-SIM",
        "tick": {"last_bp": 10245, "bid_bp": 10240, "ask_bp": 10250, "volume_delta": 850},
        "leaderboard_delta": {"cohort_id": "cohort-2026-fall", "rank": 14, "pnl_bp": 415},
        "stale": False,
        "stale_as_of": None,
        "ts_utc": "2026-12-07T09:40:00.112Z",
    }
    validator.validate(valid_frame)

    bad_ticker = dict(valid_frame, ticker="AAPL")
    with pytest.raises(jsonschema.ValidationError):
        validator.validate(bad_ticker)


def test_replay_outbox_schema_validation() -> None:
    schema_path = CONTRACTS_DIR / "replay-outbox-v1.json"
    schema = _load_json(schema_path)
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)

    valid_event = {
        "schema_version": "v1",
        "topic": "arena.replay.ticks.v1",
        "seq_id": 204891,
        "offset": 9910422,
        "partition": 3,
        "idempotency_key": "ord-7f9c2e1a-20261207-001",
        "event_type": "PAPER_ORDER_FILLED",
        "arena": "VRTX-SIM",
        "ticker": "SOLR-SIM",
        "payload": {"learner_token": "tok_cohort_88a1", "qty": 10, "fill_price_bp": 5420, "version": 4},
        "emitted_utc": "2026-12-07T09:40:00.105Z",
    }
    validator.validate(valid_event)

    bad_event = dict(valid_event, seq_id=0)
    with pytest.raises(jsonschema.ValidationError):
        validator.validate(bad_event)


def test_audit_worm_schema_enforces_zero_pii_token_cost_and_retention() -> None:
    schema_path = CONTRACTS_DIR / "audit-worm-v1.json"
    schema = _load_json(schema_path)
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)

    valid_record = {
        "schema_version": "v1",
        "audit_id": "aud-20261207-9b14e0",
        "ts_utc": "2026-12-07T09:40:00.240Z",
        "actor_role": "INSTITUTIONAL_COHORT_LEARNER",
        "opaque_session_token": "tok_cohort_88a1",
        "event_kind": "AI_TUTOR_TURN",
        "prompt_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "model_route": "VERTEX_AI_PRIMARY",
        "model_armor_verdict": "ALLOW",
        "circuit_breaker_state": "CLOSED",
        "stop_button_state": "ACTIVE",
        "tokens": {"input": 780, "output": 240, "reasoning": 192, "cache_hit": True},
        "cost_step_usd": 0.0017,
        "raw_pii_present": False,
        "retention_months": 36,
        "retention_until_utc": "2029-12-07T09:40:00.240Z",
    }
    validator.validate(valid_record)

    # Negative checks for mandatory safety & FinOps ceilings
    mutations = [
        {"raw_pii_present": True},
        {"cost_step_usd": 0.0039},
        {"tokens": {"input": 1501, "output": 240, "reasoning": 192, "cache_hit": True}},
        {"tokens": {"input": 780, "output": 401, "reasoning": 192, "cache_hit": True}},
        {"tokens": {"input": 780, "output": 240, "reasoning": 513, "cache_hit": True}},
        {"retention_months": 12},
    ]
    for patch in mutations:
        mutated = dict(valid_record, **patch)
        with pytest.raises(jsonschema.ValidationError):
            validator.validate(mutated)


def test_simulator_all_scenarios_and_determinism() -> None:
    assert SIM_SCRIPT.is_file(), f"Missing {SIM_SCRIPT}"
    cmd = [sys.executable, "-B", "-X", "utf8", str(SIM_SCRIPT), "--scenario", "all", "--seed", "42", "--json"]
    run_a = subprocess.run(cmd, capture_output=True, text=True, check=True)
    run_b = subprocess.run(cmd, capture_output=True, text=True, check=True)

    assert run_a.stdout == run_b.stdout, "Simulator output must be deterministic for fixed seed"
    report = json.loads(run_a.stdout)
    assert report["seed"] == 42
    assert report["overall_passed"] is True

    scenarios = report["scenarios"]
    # 1. Burst (~100K learners, p95 < 200 ms)
    burst = scenarios["burst"]
    assert burst["simulated_learners"] == 100000
    assert burst["p95_ms"] < 200.0
    assert burst["passed"] is True

    # 2. AI failover (< 15 s positive + 8.0s x 2 negative boundary check)
    ai = scenarios["ai-failover"]
    assert ai["positive"]["total_rto_s"] <= 13.5
    assert ai["positive"]["total_rto_s"] < 15.0
    assert ai["positive"]["rpo_events"] == 0
    assert ai["negative_boundary"]["attempt_timeout_s"] == 8.0
    assert ai["negative_boundary"]["total_rto_s"] > 15.0
    assert ai["negative_boundary"]["breaches_ceiling"] is True
    assert ai["passed"] is True

    # 3. Stop-button (<= 50 ms)
    stop = scenarios["stop-button"]
    assert stop["positive"]["halt_propagation_ms"] <= 50.0
    assert stop["positive"]["post_halt_cloud_dispatches"] == 0
    assert stop["positive"]["paper_matching_unaffected"] is True
    assert stop["negative_boundary"]["breaches_sla"] is True
    assert stop["passed"] is True

    # 4. Regional failover (< 45 s positive + 3 x 10s negative boundary check)
    reg = scenarios["regional-failover"]
    assert reg["positive"]["probe_window_s"] == 15.0
    assert reg["positive"]["total_rto_s"] <= 35.0
    assert reg["positive"]["total_rto_s"] < 45.0
    assert reg["positive"]["lost_replay_offsets"] == 0
    assert reg["negative_boundary"]["probe_window_s"] == 30.0
    assert reg["negative_boundary"]["shrinks_margin"] is True
    assert reg["passed"] is True


@pytest.mark.parametrize("scenario", ["burst", "ai-failover", "stop-button", "regional-failover"])
def test_simulator_individual_scenarios(scenario: str) -> None:
    cmd = [sys.executable, "-B", "-X", "utf8", str(SIM_SCRIPT), "--scenario", scenario, "--seed", "42", "--json"]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(res.stdout)
    assert data["overall_passed"] is True
    assert scenario in data["scenarios"]


def test_contract_files_utf8_no_bom_and_lf() -> None:
    owned = [
        CONTRACTS_DIR / "openapi-v1.yaml",
        CONTRACTS_DIR / "arena-stream-v1.json",
        CONTRACTS_DIR / "replay-outbox-v1.json",
        CONTRACTS_DIR / "audit-worm-v1.json",
        SIM_SCRIPT,
    ]
    for file_path in owned:
        raw = file_path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM forbidden in {file_path}"
        assert b"\r\n" not in raw, f"CRLF forbidden in {file_path}"
        raw.decode("utf-8")
