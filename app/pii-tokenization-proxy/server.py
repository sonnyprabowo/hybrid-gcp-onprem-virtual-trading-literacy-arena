"""Standard-library HTTP server enforcing on-premises tokenization and inbound-only detokenization."""

from __future__ import annotations

import hmac
import ipaddress
import json
import logging
import secrets
import threading
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

if __package__:
    from .tokenizer import (
        ONPREM_CORE_SUBNET,
        ONPREM_PROXY_SUBNET,
        OUTBOUND_MODE,
        PiiTokenizationVault,
        configure_proxy_logger,
    )
else:
    from tokenizer import (
        ONPREM_CORE_SUBNET,
        ONPREM_PROXY_SUBNET,
        OUTBOUND_MODE,
        PiiTokenizationVault,
        configure_proxy_logger,
    )


def _is_ip_in_boundary(
    raw_ip: str,
    network: ipaddress.IPv4Network | ipaddress.IPv6Network,
    *,
    allow_loopback: bool,
) -> bool:
    try:
        addr = ipaddress.ip_address(raw_ip.strip())
    except ValueError:
        return False
    if allow_loopback and addr.is_loopback:
        return True
    return addr in network


@dataclass(frozen=True)
class ProxyServerConfig:
    """Configuration for the local PII tokenization HTTP boundary server."""

    host: str = "127.0.0.1"
    port: int = 0
    auth_token: str | None = None
    max_body_bytes: int = 65536
    allow_loopback: bool = True


class _ProxyHandler(BaseHTTPRequestHandler):
    server: "_BoundHttpServer"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        self.server.proxy_logger.info("HTTP %s", format % args)

    def _send_json(self, status: int, body: dict[str, Any]) -> None:
        encoded = json.dumps(body, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _check_perimeter(self, allowed_net: ipaddress.IPv4Network) -> bool:
        peer_ip = self.client_address[0]
        if not _is_ip_in_boundary(peer_ip, allowed_net, allow_loopback=self.server.config.allow_loopback):
            return False

        forwarded = self.headers.get("X-Peer-IP") or self.headers.get("X-Forwarded-For")
        if forwarded:
            for hop in forwarded.split(","):
                if not _is_ip_in_boundary(hop, allowed_net, allow_loopback=False):
                    return False
        return True

    def _drain_unread_body(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return
        if 0 < length <= self.server.config.max_body_bytes:
            self.rfile.read(length)

    def _read_json_body(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_content_length"})
            return None
        if length <= 0 or length > self.server.config.max_body_bytes:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "payload_bounds_exceeded"})
            return None
        raw = self.rfile.read(length)
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
            return None
        if not isinstance(parsed, dict):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "json_object_required"})
            return None
        return parsed

    def _extract_auth_token(self) -> str:
        auth_header = self.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            return auth_header[7:].strip()
        return self.headers.get("X-OnPrem-Auth", "").strip()

    def do_GET(self) -> None:
        if self.path != "/healthz":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            return
        if not self._check_perimeter(ONPREM_PROXY_SUBNET):
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "perimeter_forbidden"})
            return
        self._send_json(
            HTTPStatus.OK,
            {
                "status": "ok",
                "service": "pii-tokenization-proxy",
                "outbound_mode": OUTBOUND_MODE,
                "raw_pii_egress_allowed": False,
            },
        )

    def do_POST(self) -> None:
        if self.path == "/tokenize":
            if not self._check_perimeter(ONPREM_PROXY_SUBNET):
                self._drain_unread_body()
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "perimeter_forbidden"})
                return
            payload = self._read_json_body()
            if payload is None:
                return
            try:
                result = self.server.vault.tokenize_request(
                    prompt=payload.get("prompt", ""),
                    session_id=payload.get("session_id", ""),
                    cohort_id=str(payload.get("cohort_id", "cohort-default")),
                    pii_fields=payload.get("pii_fields"),
                    logger=self.server.proxy_logger,
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            self._send_json(HTTPStatus.OK, result)
            return

        if self.path == "/detokenize":
            if not self._check_perimeter(ONPREM_CORE_SUBNET):
                self._drain_unread_body()
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "inbound_onprem_only"})
                return
            provided_token = self._extract_auth_token()
            if not provided_token or not hmac.compare_digest(provided_token, self.server.auth_token):
                self._drain_unread_body()
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "authentication_required"})
                return
            header_dir = self.headers.get("X-Traffic-Direction", "inbound").lower()
            if header_dir != "inbound":
                self._drain_unread_body()
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "outbound_detokenization_forbidden"})
                return
            payload = self._read_json_body()
            if payload is None:
                return
            body_dir = str(payload.get("direction", "inbound")).lower()
            if body_dir != "inbound":
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "outbound_detokenization_forbidden"})
                return
            try:
                result = self.server.vault.detokenize_inbound(
                    payload.get("text", ""),
                    session_id=payload.get("session_id", ""),
                    logger=self.server.proxy_logger,
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            self._send_json(HTTPStatus.OK, result)
            return

        self._drain_unread_body()
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})


class _BoundHttpServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        config: ProxyServerConfig,
        vault: PiiTokenizationVault,
        auth_token: str,
        proxy_logger: logging.Logger,
    ) -> None:
        self.config = config
        self.vault = vault
        self.auth_token = auth_token
        self.proxy_logger = proxy_logger
        super().__init__((config.host, config.port), _ProxyHandler)


class ProxyHttpServer:
    """Lifecycle wrapper around the threaded PII tokenization proxy HTTP server."""

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
        auth_token: str | None = None,
        vault: PiiTokenizationVault | None = None,
        log_stream: Any = None,
    ) -> None:
        self.vault = vault if vault is not None else PiiTokenizationVault()
        self.auth_token = auth_token if auth_token is not None else secrets.token_urlsafe(32)
        self.config = ProxyServerConfig(host=host, port=port, auth_token=self.auth_token)
        self.logger = configure_proxy_logger(
            f"pii_proxy.{id(self)}",
            stream=log_stream,
            vault=self.vault,
        )
        self._httpd: _BoundHttpServer | None = None
        self._thread: threading.Thread | None = None
        self.port: int = port

    def start(self) -> "ProxyHttpServer":
        """Bind socket and begin serving HTTP endpoints in a daemon thread."""
        httpd = _BoundHttpServer(self.config, self.vault, self.auth_token, self.logger)
        self._httpd = httpd
        self.port = httpd.server_address[1]
        self._thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        """Shutdown HTTP server and release listening socket."""
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def __enter__(self) -> "ProxyHttpServer":
        return self.start()

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.stop()
