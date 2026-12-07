"""Entrypoint wiring tokenizer and HTTP perimeter server for the PII proxy."""

from __future__ import annotations

import argparse
import io
import json
import time
import urllib.request
from typing import Any, Sequence

if __package__:
    from . import server, tokenizer
else:
    import server
    import tokenizer


def run_self_test() -> dict[str, Any]:
    """Exercise tokenization, HTTP boundary enforcement, inbound detokenization, and log scrubbing."""
    log_buf = io.StringIO()
    vault = tokenizer.PiiTokenizationVault()
    logger = tokenizer.configure_proxy_logger("pii_proxy.self_test", stream=log_buf, vault=vault)
    cfg = server.ProxyServerConfig(host="127.0.0.1", port=0)

    with server.ProxyHttpServer(host=cfg.host, port=cfg.port, vault=vault, log_stream=log_buf) as srv:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{srv.port}/healthz", timeout=2.0) as resp:
            health = json.loads(resp.read().decode("utf-8"))

        tok_env = vault.tokenize_request(
            prompt="Student Alex Rivera (NAT-112233-44) asks about VRTX-SIM volatility.",
            session_id="self-test-session",
            cohort_id="cohort-2026-fall",
            pii_fields={"student_name": "Alex Rivera", "national_id": "NAT-112233-44"},
            logger=logger,
        )
        tok_id = vault.lookup_token("self-test-session", "student_name", "Alex Rivera") or ""
        detok = vault.detokenize_inbound(f"Summary for {tok_id}", session_id="self-test-session", logger=logger)

    logs = log_buf.getvalue()
    raw_leaked = ("Alex Rivera" in logs) or ("NAT-112233-44" in logs)
    return {
        "status": health.get("status", "error"),
        "raw_pii_egress": tok_env["raw_pii_egress"],
        "restored_count": detok["restored_count"],
        "raw_pii_in_logs": raw_leaked,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the sovereign PII tokenization proxy CLI."""
    parser = argparse.ArgumentParser(description="Sovereign on-premises PII tokenization proxy")
    parser.add_argument("--self-test", action="store_true", help="Run local self-test and exit")
    parser.add_argument("--serve", action="store_true", help="Start HTTP proxy server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind IP address")
    parser.add_argument("--port", type=int, default=8081, help="Bind TCP port")
    args = parser.parse_args(argv)

    if args.serve:
        with server.ProxyHttpServer(host=args.host, port=args.port) as srv:
            print(json.dumps({"status": "listening", "host": args.host, "port": srv.port}), flush=True)
            try:
                while True:
                    time.sleep(0.5)
            except KeyboardInterrupt:
                return 0

    summary = run_self_test()
    print(json.dumps(summary), flush=True)
    ok = summary["status"] == "ok" and summary["raw_pii_egress"] == 0 and not summary["raw_pii_in_logs"]
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
