"""Deterministic sovereign OpenAI-compatible Mock-vLLM HTTP server."""

from __future__ import annotations

import hashlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from typing import Any

MAX_BODY_BYTES = 65536
MAX_OUTPUT_TOKENS = 400
MODEL_ID = "sovereign-literacy-tutor"
SOVEREIGN_ENDPOINT = "10.144.20.20:8000"

ARTICLE_50_DISCLOSURE = (
    "EU AI Act Article 50 Notice: Automated AI financial-literacy coach response "
    "from the sovereign VRTX-SIM local fallback runtime."
)
NON_ADVISORY_DISCLAIMER = (
    "Educational Simulation Only — Not Investment Advice: VRTX-SIM, SOLR-SIM, and ACME "
    "are synthetic learning instruments."
)


def _truncate_words(text: str, max_tokens: int) -> tuple[str, int]:
    capped = max(1, min(max_tokens, MAX_OUTPUT_TOKENS))
    words = text.split()
    if len(words) <= capped:
        return " ".join(words), len(words)
    return " ".join(words[:capped]), capped


def build_educational_reply(user_text: str, requested_max_tokens: int) -> tuple[str, int]:
    """Produce a deterministic, bounded educational response with Article 50 disclosure."""
    lower = user_text.lower()
    if "limit" in lower or "order" in lower:
        lesson = (
            "Sovereign Local Coaching: A limit buy order on VRTX-SIM, SOLR-SIM, or ACME sets "
            "your maximum fill price in basis points and rests on the simulated book until "
            "liquidity matches at or below your limit."
        )
    elif "risk" in lower or "drawdown" in lower or "spread" in lower:
        lesson = (
            "Sovereign Local Coaching: Compare bid-ask spread, order-book depth, and maximum "
            "drawdown across VRTX-SIM, SOLR-SIM, and ACME to measure simulated slippage."
        )
    else:
        lesson = (
            "Sovereign Local Coaching: Study simulated order-book depth, position sizing, and "
            "portfolio diversification across VRTX-SIM, SOLR-SIM, and ACME."
        )
    full_text = f"{ARTICLE_50_DISCLOSURE} {lesson} {NON_ADVISORY_DISCLAIMER}"
    return _truncate_words(full_text, requested_max_tokens)


class _MockVllmHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _drain_unread_body(self) -> None:
        raw_len = self.headers.get("Content-Length")
        if not raw_len:
            return
        try:
            length = int(raw_len)
        except ValueError:
            return
        remaining = max(0, min(length, MAX_BODY_BYTES * 2))
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, 8192))
            if not chunk:
                break
            remaining -= len(chunk)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self._send_json(
                HTTPStatus.OK,
                {"status": "ok", "model": MODEL_ID, "endpoint": SOVEREIGN_ENDPOINT},
            )
            return
        if self.path == "/v1/models":
            self._send_json(
                HTTPStatus.OK,
                {"object": "list", "data": [{"id": MODEL_ID, "object": "model"}]},
            )
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/v1/chat/completions":
            self._drain_unread_body()
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._drain_unread_body()
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_content_length"})
            return

        if length <= 0 or length > MAX_BODY_BYTES:
            self._drain_unread_body()
            status = (
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE
                if length > MAX_BODY_BYTES
                else HTTPStatus.BAD_REQUEST
            )
            self._send_json(status, {"error": "invalid_payload_size"})
            return

        raw_body = self.rfile.read(length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "malformed_json"})
            return

        if not isinstance(payload, dict) or not isinstance(payload.get("messages"), list):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "messages_required"})
            return

        raw_max = payload.get("max_tokens", MAX_OUTPUT_TOKENS)
        try:
            requested_max = int(raw_max)
        except (TypeError, ValueError):
            requested_max = MAX_OUTPUT_TOKENS
        requested_max = max(1, min(requested_max, MAX_OUTPUT_TOKENS))

        user_chunks = [
            str(m.get("content", ""))
            for m in payload["messages"]
            if isinstance(m, dict) and m.get("role") == "user"
        ]
        user_text = " ".join(user_chunks).strip()
        reply_text, completion_tokens = build_educational_reply(user_text, requested_max)
        prompt_tokens = len(user_text.split())
        digest = hashlib.sha256(user_text.encode("utf-8")).hexdigest()[:12]

        self._send_json(
            HTTPStatus.OK,
            {
                "id": f"chatcmpl-sovereign-{digest}",
                "object": "chat.completion",
                "model": MODEL_ID,
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": reply_text},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
            },
        )


def create_server(host: str = "0.0.0.0", port: int = 8000) -> ThreadingHTTPServer:
    """Instantiate the OpenAI-compatible Mock-vLLM HTTP server."""
    ThreadingHTTPServer.allow_reuse_address = True
    return ThreadingHTTPServer((host, port), _MockVllmHandler)


def main() -> None:
    host = os.environ.get("MOCK_VLLM_HOST", "0.0.0.0")
    port = int(os.environ.get("MOCK_VLLM_PORT", "8000"))
    server = create_server(host=host, port=port)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
