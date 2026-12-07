"""Runnable HTTP/CLI service wiring the <=50ms stop-button controller and 36-month WORM audit store."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

try:
    from .controller import (
        VALID_MODES,
        VALID_STATES,
        AuthenticationError,
        AuthorizationError,
        ControllerValidationError,
        StopButtonController,
        TokenManager,
        authorize_admin_read,
    )
    from .worm_audit import (
        RETENTION_MONTHS,
        AuditValidationError,
        PiiViolationError,
        WormAuditStore,
        WormImmutabilityError,
        compute_retention_until_utc,
        hash_prompt,
    )
except ImportError:
    from controller import (
        VALID_MODES,
        VALID_STATES,
        AuthenticationError,
        AuthorizationError,
        ControllerValidationError,
        StopButtonController,
        TokenManager,
        authorize_admin_read,
    )
    from worm_audit import (
        RETENTION_MONTHS,
        AuditValidationError,
        PiiViolationError,
        WormAuditStore,
        WormImmutabilityError,
        compute_retention_until_utc,
        hash_prompt,
    )

MAX_PAYLOAD_BYTES = 65536


class PayloadTooLargeError(ValueError):
    """Raised when an HTTP request body exceeds the 64 KB ceiling (HTTP 413)."""


class StopAuditApp:
    """Application facade wiring StopButtonController, WormAuditStore, and RBAC TokenManager."""

    def __init__(
        self,
        controller: StopButtonController | None = None,
        audit_store: WormAuditStore | None = None,
        token_manager: TokenManager | None = None,
    ) -> None:
        self.controller = controller if controller is not None else StopButtonController()
        self.audit_store = audit_store if audit_store is not None else WormAuditStore()
        self.token_manager = token_manager if token_manager is not None else TokenManager()

    def handle_healthz(self) -> tuple[int, dict[str, Any]]:
        """Local process liveness check isolated from external dependencies."""
        return HTTPStatus.OK, {"status": "ok", "service": "ai-stop-audit"}

    def handle_get_ai_stop(self, auth_header: str | None) -> tuple[int, dict[str, Any]]:
        """Read current stop-button state (MFA moderator or SRE operator only)."""
        try:
            caller = self.token_manager.verify_header(auth_header)
            authorize_admin_read(caller)
        except AuthenticationError as exc:
            return HTTPStatus.UNAUTHORIZED, {"code": "UNAUTHORIZED", "message": str(exc)}
        except AuthorizationError as exc:
            return HTTPStatus.FORBIDDEN, {"code": "FORBIDDEN", "message": str(exc)}

        snap = self.controller.snapshot
        return HTTPStatus.OK, {
            "state": snap.state,
            "mode": snap.mode,
            "reason": snap.reason,
            "version": snap.version,
            "updated_utc": snap.updated_utc,
        }

    def handle_post_ai_stop(self, auth_header: str | None, raw_body: bytes) -> tuple[int, dict[str, Any]]:
        """Toggle AI stop-button state in <=50ms and persist zero-PII 36-month WORM audit entry."""
        try:
            caller = self.token_manager.verify_header(auth_header)
            if len(raw_body) > MAX_PAYLOAD_BYTES:
                raise PayloadTooLargeError("Payload exceeds 65536 byte ceiling")
            try:
                body = json.loads(raw_body.decode("utf-8"))
            except Exception as exc:
                raise ControllerValidationError("Request body must be valid UTF-8 JSON") from exc

            if not isinstance(body, dict):
                raise ControllerValidationError("Request body must be a JSON object")
            expected_keys = {"state", "mode", "reason"}
            if set(body.keys()) != expected_keys:
                raise ControllerValidationError("Request must contain exactly state, mode, and reason")

            state = body.get("state")
            mode = body.get("mode")
            reason = body.get("reason")
            if state not in VALID_STATES or mode not in VALID_MODES or not isinstance(reason, str):
                raise ControllerValidationError("Invalid state, mode, or reason field")

            receipt = self.controller.toggle(caller=caller, state=state, mode=mode, reason=reason)
            audit_id = f"aud-{uuid.uuid4().hex[:16]}"
            model_route = "NONE"
            if state == "HALTED":
                model_route = "ONPREM_VLLM" if mode == "local_vllm" else "STATIC_HINT"

            audit_record = {
                "schema_version": "v1",
                "audit_id": audit_id,
                "ts_utc": receipt.ts_utc,
                "actor_role": caller.actor_role,
                "opaque_session_token": caller.opaque_session_token,
                "event_kind": "AI_STOP_BUTTON_TOGGLE",
                "prompt_sha256": hash_prompt(reason.strip()),
                "model_route": model_route,
                "model_armor_verdict": "BYPASSED_STOP" if state == "HALTED" else "NOT_APPLICABLE",
                "circuit_breaker_state": "CLOSED",
                "stop_button_state": receipt.state,
                "tokens": {"input": 0, "output": 0, "reasoning": 0, "cache_hit": False},
                "cost_step_usd": 0.0,
                "raw_pii_present": False,
                "retention_months": RETENTION_MONTHS,
                "retention_until_utc": compute_retention_until_utc(receipt.ts_utc, months=RETENTION_MONTHS),
            }
            self.audit_store.append(audit_record)
            return HTTPStatus.OK, {
                "state": receipt.state,
                "mode": receipt.mode,
                "propagation_ms": receipt.propagation_ms,
                "audit_id": audit_id,
                "ts_utc": receipt.ts_utc,
            }
        except AuthenticationError as exc:
            return HTTPStatus.UNAUTHORIZED, {"code": "UNAUTHORIZED", "message": str(exc)}
        except AuthorizationError as exc:
            return HTTPStatus.FORBIDDEN, {"code": "FORBIDDEN", "message": str(exc)}
        except PayloadTooLargeError as exc:
            return HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"code": "PAYLOAD_TOO_LARGE", "message": str(exc)}
        except (ControllerValidationError, AuditValidationError, PiiViolationError) as exc:
            return HTTPStatus.BAD_REQUEST, {"code": "VALIDATION_ERROR", "message": str(exc)}

    def handle_get_audit(self, auth_header: str | None, query_string: str) -> tuple[int, dict[str, Any]]:
        """Read bounded zero-PII WORM audit records with chain integrity verification."""
        try:
            caller = self.token_manager.verify_header(auth_header)
            authorize_admin_read(caller)
        except AuthenticationError as exc:
            return HTTPStatus.UNAUTHORIZED, {"code": "UNAUTHORIZED", "message": str(exc)}
        except AuthorizationError as exc:
            return HTTPStatus.FORBIDDEN, {"code": "FORBIDDEN", "message": str(exc)}

        params = parse_qs(query_string, keep_blank_values=False)
        limit = 25
        if "limit" in params:
            try:
                limit = int(params["limit"][0])
            except (ValueError, IndexError):
                return HTTPStatus.BAD_REQUEST, {"code": "INVALID_LIMIT", "message": "limit must be an integer 1..100"}
        if limit < 1 or limit > 100:
            return HTTPStatus.BAD_REQUEST, {"code": "INVALID_LIMIT", "message": "limit must be between 1 and 100"}

        try:
            chain_valid = self.audit_store.verify_chain()
        except WormImmutabilityError as exc:
            return HTTPStatus.INTERNAL_SERVER_ERROR, {"code": "WORM_TAMPER_DETECTED", "message": str(exc)}

        entries = self.audit_store.list_entries(limit=limit)
        return HTTPStatus.OK, {
            "chain_valid": chain_valid,
            "count": len(entries),
            "entries": entries,
        }


class _StopAuditRequestHandler(BaseHTTPRequestHandler):
    """HTTP/1.1 handler delegating routes to StopAuditApp."""

    def __init__(self, *args: Any, app: StopAuditApp, **kwargs: Any) -> None:
        self._app = app
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, status_code: int, body: dict[str, Any]) -> None:
        encoded = json.dumps(body, separators=(",", ":")).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        auth_header = self.headers.get("Authorization")
        if parsed.path == "/api/v1/healthz":
            code, payload = self._app.handle_healthz()
        elif parsed.path == "/api/v1/admin/ai-stop":
            code, payload = self._app.handle_get_ai_stop(auth_header)
        elif parsed.path == "/api/v1/admin/audit":
            code, payload = self._app.handle_get_audit(auth_header, parsed.query)
        else:
            code, payload = HTTPStatus.NOT_FOUND, {"code": "NOT_FOUND", "message": "Route not found"}
        self._send_json(code, payload)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        auth_header = self.headers.get("Authorization")
        content_len_raw = self.headers.get("Content-Length", "0")
        try:
            content_len = int(content_len_raw)
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"code": "INVALID_LENGTH", "message": "Invalid Content-Length"})
            return
        if content_len < 0:
            self._send_json(HTTPStatus.BAD_REQUEST, {"code": "INVALID_LENGTH", "message": "Negative Content-Length"})
            return
        if content_len > MAX_PAYLOAD_BYTES:
            # Drain bounded unread request body in 16 KB chunks before replying to avoid Windows WinSock RST (10053).
            remaining = min(content_len, 1024 * 1024)
            while remaining > 0:
                chunk = self.rfile.read(min(16384, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
            self._send_json(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {"code": "PAYLOAD_TOO_LARGE", "message": "Payload exceeds 65536 byte ceiling"},
            )
            return
        raw_body = self.rfile.read(content_len) if content_len > 0 else b""
        if parsed.path == "/api/v1/admin/ai-stop":
            code, payload = self._app.handle_post_ai_stop(auth_header, raw_body)
        else:
            code, payload = HTTPStatus.NOT_FOUND, {"code": "NOT_FOUND", "message": "Route not found"}
        self._send_json(code, payload)


def create_http_server(app: StopAuditApp, host: str = "127.0.0.1", port: int = 8084) -> ThreadingHTTPServer:
    """Create a multi-threaded HTTP server bound to `host:port` for the stop-audit service."""
    handler_cls = partial(_StopAuditRequestHandler, app=app)
    return ThreadingHTTPServer((host, port), handler_cls)


def main(argv: list[str] | None = None) -> int:
    """CLI and HTTP service entrypoint for ai-stop-audit."""
    parser = argparse.ArgumentParser(description="Operator <=50ms AI Stop-Button & 36-Month WORM Audit Service")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8084)
    parser.add_argument("--storage-path", type=Path, default=None)
    parser.add_argument("--schema-path", type=Path, default=None)
    parser.add_argument("--check-health", action="store_true", help="Print health JSON and exit")
    parser.add_argument("--status", action="store_true", help="Print stop-button snapshot & audit chain status")
    args = parser.parse_args(argv)

    store = WormAuditStore(schema_path=args.schema_path, storage_path=args.storage_path)
    app = StopAuditApp(controller=StopButtonController(), audit_store=store)

    if args.check_health:
        _, payload = app.handle_healthz()
        print(json.dumps(payload))
        return 0

    if args.status:
        snap = app.controller.snapshot
        chain_valid = app.audit_store.verify_chain()
        print(
            json.dumps(
                {
                    "state": snap.state,
                    "mode": snap.mode,
                    "version": snap.version,
                    "audit_entries": len(app.audit_store.list_entries(limit=100)),
                    "chain_valid": chain_valid,
                }
            )
        )
        return 0

    server = create_http_server(app, host=args.host, port=args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
