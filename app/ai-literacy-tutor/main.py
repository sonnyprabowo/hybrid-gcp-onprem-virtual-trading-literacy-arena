"""FastAPI + pure-Python HTTP gateway wiring the AI Literacy Tutor service."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from threading import Lock
from typing import Any

if __package__:
    from . import adapter, circuit_breaker, prompt_guard
    from .safety import model_armor
else:
    import adapter
    import circuit_breaker
    import prompt_guard
    import safety
    from safety import model_armor

try:
    from fastapi import FastAPI, Request, Response
except ImportError:
    FastAPI = None  # type: ignore[assignment]
    Request = Any  # type: ignore[misc, assignment]
    Response = Any  # type: ignore[misc, assignment]

MAX_BODY_BYTES = 65536
_HITL_DECISION_RE = re.compile(r"^/api/v1/admin/hitl/([A-Za-z0-9_-]{1,64})/decision$")

_LEARNER_ROLES = {"PUBLIC_RETAIL_LEARNER", "INSTITUTIONAL_COHORT_LEARNER"}
_MODERATOR_ROLE = "INSTRUCTOR_SAFETY_MODERATOR"
_SRE_ROLE = "PLATFORM_SRE_OPERATOR"


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class AuthPrincipal:
    """Authenticated caller identity and verified MFA/RBAC claims."""

    subject_token: str
    role: str
    mfa_verified: bool = False


def parse_bearer_principal(auth_header: str | None) -> AuthPrincipal | None:
    """Default-deny Bearer credential parser supporting retail, cohort, MFA moderator, and WIF SRE."""
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    raw = auth_header[7:].strip()
    parts = raw.split(":")
    if len(parts) < 2 or not parts[1]:
        return None
    kind, subject = parts[0], parts[1]
    flags = set(parts[2:])
    if kind == "retail":
        return AuthPrincipal(subject_token=subject, role="PUBLIC_RETAIL_LEARNER")
    if kind == "cohort":
        return AuthPrincipal(subject_token=subject, role="INSTITUTIONAL_COHORT_LEARNER")
    if kind == "mod":
        return AuthPrincipal(
            subject_token=subject,
            role=_MODERATOR_ROLE,
            mfa_verified=("mfa" in flags),
        )
    if kind == "sre":
        return AuthPrincipal(subject_token=subject, role=_SRE_ROLE, mfa_verified=True)
    return None


class LearnerDataStore:
    """In-memory pseudonymous portfolio/course/badge store supporting DSAR export & hard-delete."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._records: dict[str, dict[str, Any]] = {}
        self._deleted: set[str] = set()

    def ensure_learner(self, subject_token: str) -> None:
        with self._lock:
            if subject_token in self._deleted:
                return
            if subject_token not in self._records:
                self._records[subject_token] = {
                    "portfolio": {
                        "portfolio_id": subject_token,
                        "virtual_cash_bp": 10000000,
                        "version": 1,
                        "positions": [{"ticker": "VRTX-SIM", "qty": 10, "avg_cost_bp": 10240}],
                        "recent_fills": [],
                        "stale": False,
                        "stale_as_of": None,
                    },
                    "completed_courses": ["intro-limit-orders"],
                    "badges": ["badge-vrtx-sim-starter"],
                }

    def export_learner(self, subject_token: str) -> dict[str, Any] | None:
        self.ensure_learner(subject_token)
        with self._lock:
            if subject_token in self._deleted or subject_token not in self._records:
                return None
            rec = self._records[subject_token]
            return {
                "subject_token": subject_token,
                "exported_utc": _utc_iso(),
                "portfolio": dict(rec["portfolio"]),
                "completed_courses": list(rec["completed_courses"]),
                "badges": list(rec["badges"]),
            }

    def hard_delete(self, subject_token: str) -> bool:
        self.ensure_learner(subject_token)
        with self._lock:
            if subject_token in self._deleted or subject_token not in self._records:
                return False
            self._records.pop(subject_token, None)
            self._deleted.add(subject_token)
            return True


def _json_response(status: int, body: dict[str, Any]) -> tuple[int, dict[str, str], bytes]:
    raw = json.dumps(body, separators=(",", ":")).encode("utf-8")
    return status, {"Content-Type": "application/json; charset=utf-8"}, raw


def _error_response(status: int, code: str, message: str) -> tuple[int, dict[str, str], bytes]:
    return _json_response(status, {"code": code, "message": message[:512]})


class TutorGatewayApp:
    """Protocol-agnostic gateway wiring prompt guard, Model Armor, circuit breaker, and adapter."""

    def __init__(
        self,
        tutor_adapter: adapter.ArenaTutorAdapter | None = None,
        learner_store: LearnerDataStore | None = None,
        region: str | None = None,
    ) -> None:
        self.prompt_guard = prompt_guard.PromptGuard()
        self.screener = model_armor.ModelArmorScreener()
        self.hitl_store = model_armor.HitlQueueStore()
        self.hint_engine = model_armor.StaticEducationalHintEngine()
        self.circuit_breaker = circuit_breaker.CircuitBreaker()
        self.stop_controller = adapter.StopButtonController()
        self.audit_store = adapter.WormAuditStore()
        self.tutor = tutor_adapter or adapter.ArenaTutorAdapter(
            prompt_guard=self.prompt_guard,
            screener=self.screener,
            hitl_store=self.hitl_store,
            hint_engine=self.hint_engine,
            circuit_breaker=self.circuit_breaker,
            stop_controller=self.stop_controller,
            audit_store=self.audit_store,
        )
        self.learner_store = learner_store or LearnerDataStore()
        self.region = region or os.environ.get("ARENA_REGION", "us-central1")
        self.degraded = False

    async def handle_request_async(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        body_bytes: bytes = b"",
    ) -> tuple[int, dict[str, str], bytes]:
        clean_path = path.split("?", 1)[0]
        hdrs = {k.lower(): v for k, v in (headers or {}).items()}

        if len(body_bytes) > MAX_BODY_BYTES:
            return _error_response(413, "PAYLOAD_TOO_LARGE", "Request body exceeds 65536 byte ceiling.")

        if method == "GET" and clean_path == "/api/v1/healthz":
            return _json_response(200, {"status": "ok", "service": "ai-literacy-tutor"})

        if method == "GET" and clean_path == "/api/v1/readyz":
            status_label = "degraded_ready" if self.degraded else "ready"
            return _json_response(
                200,
                {"status": status_label, "region": self.region, "degraded": self.degraded},
            )

        principal = parse_bearer_principal(hdrs.get("authorization"))
        if principal is None:
            return _error_response(401, "UNAUTHORIZED", "Missing or invalid Bearer credential.")

        if method == "POST" and clean_path == "/api/v1/tutor/ask":
            if principal.role not in _LEARNER_ROLES:
                return _error_response(403, "FORBIDDEN", "Caller role cannot invoke learner tutor.")
            try:
                payload = json.loads(body_bytes.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return _error_response(400, "INVALID_JSON", "Malformed JSON request payload.")
            if not isinstance(payload, dict):
                return _error_response(400, "INVALID_REQUEST", "Request body must be a JSON object.")
            allowed = {"lesson_id", "tokenized_prompt", "locale"}
            if set(payload.keys()) - allowed:
                return _error_response(400, "INVALID_FIELDS", "Unexpected fields in TutorAskRequest.")
            lesson_id = payload.get("lesson_id")
            tokenized_prompt = payload.get("tokenized_prompt")
            locale = payload.get("locale", "en-US")
            if (
                not isinstance(lesson_id, str)
                or not (1 <= len(lesson_id) <= 64)
                or not isinstance(tokenized_prompt, str)
                or not tokenized_prompt.strip()
                or not isinstance(locale, str)
                or len(locale) > 16
            ):
                return _error_response(400, "INVALID_REQUEST", "Invalid lesson_id or tokenized_prompt.")

            self.learner_store.ensure_learner(principal.subject_token)
            result = await self.tutor.ask(
                prompt_guard.TokenizedPrompt(
                    lesson_id=lesson_id,
                    tokenized_text=tokenized_prompt,
                    actor_role=principal.role,
                    opaque_session_token=principal.subject_token,
                    locale=locale,
                )
            )
            return _json_response(
                200,
                {
                    "answer": result.answer,
                    "route": result.route,
                    "article50_disclosure": result.article50_disclosure,
                    "non_advisory_disclaimer": result.non_advisory_disclaimer,
                    "hitl_queued": result.hitl_queued,
                    "input_tokens_pruned": result.input_tokens_pruned,
                    "output_tokens": result.output_tokens,
                    "latency_ms": result.latency_ms,
                },
            )

        if method == "GET" and clean_path == "/api/v1/me/export":
            if principal.role not in _LEARNER_ROLES:
                return _error_response(403, "FORBIDDEN", "DSAR export requires learner role.")
            bundle = self.learner_store.export_learner(principal.subject_token)
            if bundle is None:
                return _error_response(404, "NOT_FOUND", "Learner record absent.")
            await self.tutor.commit_worm_audit(
                adapter.build_governance_audit(
                    actor_role=principal.role,
                    opaque_session_token=principal.subject_token,
                    event_kind="DSAR_EXPORT",
                    stop_button_state=self.tutor.stop_controller.get_state().state,
                    circuit_breaker_state=self.tutor.circuit_breaker.current_state(),
                    subject_ref=principal.subject_token,
                )
            )
            return _json_response(200, bundle)

        if method == "DELETE" and clean_path == "/api/v1/me":
            if principal.role not in _LEARNER_ROLES:
                return _error_response(403, "FORBIDDEN", "DSAR delete requires learner role.")
            deleted = self.learner_store.hard_delete(principal.subject_token)
            if not deleted:
                return _error_response(404, "NOT_FOUND", "Learner already absent.")
            await self.tutor.commit_worm_audit(
                adapter.build_governance_audit(
                    actor_role=principal.role,
                    opaque_session_token=principal.subject_token,
                    event_kind="DSAR_DELETE",
                    stop_button_state=self.tutor.stop_controller.get_state().state,
                    circuit_breaker_state=self.tutor.circuit_breaker.current_state(),
                    subject_ref=principal.subject_token,
                )
            )
            return _json_response(
                200,
                {
                    "subject_token": principal.subject_token,
                    "deleted": True,
                    "deleted_utc": _utc_iso(),
                },
            )

        if method == "GET" and clean_path == "/api/v1/admin/hitl":
            if principal.role != _MODERATOR_ROLE or not principal.mfa_verified:
                return _error_response(
                    403, "FORBIDDEN", "Requires MFA-verified safety moderator role."
                )
            items = [t.to_summary() for t in self.tutor.hitl_store.list_pending()]
            return _json_response(200, {"items": items})

        hitl_match = _HITL_DECISION_RE.match(clean_path)
        if method == "POST" and hitl_match:
            if principal.role != _MODERATOR_ROLE or not principal.mfa_verified:
                return _error_response(
                    403, "FORBIDDEN", "Requires MFA-verified safety moderator role."
                )
            try:
                payload = json.loads(body_bytes.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return _error_response(400, "INVALID_JSON", "Malformed JSON request payload.")
            if not isinstance(payload, dict) or set(payload.keys()) != {
                "decision",
                "rationale",
                "version",
            }:
                return _error_response(400, "INVALID_REQUEST", "Invalid HitlDecisionRequest.")
            decision = payload["decision"]
            rationale = payload["rationale"]
            version = payload["version"]
            if (
                decision not in {"APPROVED_RELEASE", "REJECTED_STATIC_ONLY"}
                or not isinstance(rationale, str)
                or not (1 <= len(rationale) <= 1000)
                or not isinstance(version, int)
                or isinstance(version, bool)
                or version < 1
            ):
                return _error_response(400, "INVALID_REQUEST", "Invalid HITL decision parameters.")

            hitl_id = hitl_match.group(1)
            try:
                ticket = self.tutor.hitl_store.decide(
                    hitl_id=hitl_id,
                    decision=decision,
                    rationale=rationale,
                    expected_version=version,
                    moderator_token=principal.subject_token,
                )
            except model_armor.HitlNotFoundError:
                return _error_response(404, "NOT_FOUND", "HITL queue ticket not found.")
            except model_armor.ConcurrencyConflictError as exc:
                return _error_response(409, "VERSION_CONFLICT", str(exc))

            audit_rec = adapter.build_governance_audit(
                actor_role=principal.role,
                opaque_session_token=principal.subject_token,
                event_kind="HITL_DECISION",
                stop_button_state=self.tutor.stop_controller.get_state().state,
                circuit_breaker_state=self.tutor.circuit_breaker.current_state(),
                subject_ref=f"{hitl_id}:{decision}:{ticket.version}",
            )
            await self.tutor.commit_worm_audit(audit_rec)
            return _json_response(
                200,
                {
                    "hitl_id": ticket.hitl_id,
                    "decision": ticket.status,
                    "version": ticket.version,
                    "audit_id": audit_rec.audit_id,
                    "ts_utc": ticket.decided_utc or audit_rec.ts_utc,
                },
            )

        if method == "POST" and clean_path == "/api/v1/admin/ai-stop":
            allowed_stop = (
                (principal.role == _MODERATOR_ROLE and principal.mfa_verified)
                or principal.role == _SRE_ROLE
            )
            if not allowed_stop:
                return _error_response(403, "FORBIDDEN", "Forbidden for learner roles or unverified MFA.")
            try:
                payload = json.loads(body_bytes.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return _error_response(400, "INVALID_JSON", "Malformed JSON request payload.")
            if not isinstance(payload, dict) or set(payload.keys()) != {"state", "mode", "reason"}:
                return _error_response(400, "INVALID_REQUEST", "Invalid AiStopRequest.")
            state = payload["state"]
            mode = payload["mode"]
            reason = payload["reason"]
            if (
                state not in {"ACTIVE", "HALTED"}
                or mode not in {"static_hint", "local_vllm"}
                or not isinstance(reason, str)
                or not (1 <= len(reason) <= 500)
            ):
                return _error_response(400, "INVALID_REQUEST", "Invalid stop-button parameters.")

            stop_receipt = self.tutor.stop_controller.set_state(state=state, mode=mode, reason=reason)
            audit_rec = adapter.build_governance_audit(
                actor_role=principal.role,
                opaque_session_token=principal.subject_token,
                event_kind="AI_STOP_BUTTON_TOGGLE",
                stop_button_state=state,
                circuit_breaker_state=self.tutor.circuit_breaker.current_state(),
                subject_ref=f"{state}:{mode}",
            )
            await self.tutor.commit_worm_audit(audit_rec)
            return _json_response(
                200,
                {
                    "state": stop_receipt["state"],
                    "mode": stop_receipt["mode"],
                    "propagation_ms": stop_receipt["propagation_ms"],
                    "audit_id": audit_rec.audit_id,
                    "ts_utc": stop_receipt["ts_utc"],
                },
            )

        return _error_response(404, "NOT_FOUND", f"Route {method} {clean_path} not found.")

    def handle_request(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        body_bytes: bytes = b"",
    ) -> tuple[int, dict[str, str], bytes]:
        return asyncio.run(self.handle_request_async(method, path, headers, body_bytes))


def create_fastapi_app(gateway: TutorGatewayApp | None = None) -> Any:
    """Return a wired FastAPI application when fastapi is installed, else None."""
    if FastAPI is None:
        return None
    gw = gateway or TutorGatewayApp()
    app = FastAPI(title="Virtual Trading Literacy Arena AI Tutor", version="1.0.0")

    @app.api_route("/api/v1/{full_path:path}", methods=["GET", "POST", "DELETE"])
    async def _dispatch(full_path: str, request: Request) -> Response:
        raw_body = await request.body()
        status, resp_headers, content = await gw.handle_request_async(
            method=request.method,
            path=f"/api/v1/{full_path}",
            headers=dict(request.headers),
            body_bytes=raw_body,
        )
        return Response(content=content, status_code=status, headers=resp_headers)

    return app


def serve_http(
    gateway: TutorGatewayApp,
    host: str = "127.0.0.1",
    port: int = 0,
) -> tuple[ThreadingHTTPServer, str]:
    """Start a stdlib ThreadingHTTPServer backed by TutorGatewayApp."""

    class _TutorHandler(BaseHTTPRequestHandler):
        def _dispatch(self, method: str) -> None:
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(length) if length > 0 else b""
            status, resp_headers, payload = gateway.handle_request(
                method=method,
                path=self.path,
                headers=dict(self.headers.items()),
                body_bytes=body,
            )
            self.send_response(status)
            for k, v in resp_headers.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        def do_DELETE(self) -> None:
            self._dispatch("DELETE")

        def log_message(self, _format: str, *_args: object) -> None:
            return

    server = ThreadingHTTPServer((host, port), _TutorHandler)
    bound_host, bound_port = server.server_address
    return server, f"http://{bound_host}:{bound_port}"


if __name__ == "__main__":
    gw = TutorGatewayApp()
    if FastAPI is not None:
        import uvicorn

        uvicorn.run(create_fastapi_app(gw), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
    else:
        srv, _url = serve_http(gw, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
        srv.serve_forever()
