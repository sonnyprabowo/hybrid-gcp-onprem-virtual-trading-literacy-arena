"""CLI entrypoint wiring the one-way market-feed diode and reverse-drop listener."""

from __future__ import annotations

import argparse
import json
import socket
import time
from typing import Any, Sequence

if __package__:
    from .diode import OneWayMarketDiode, ReverseDiodeListener
else:
    from diode import OneWayMarketDiode, ReverseDiodeListener


def run_self_test() -> dict[str, Any]:
    """Run an offline verification pass of sanitization, brownout drain, and reverse DROP."""
    diode = OneWayMarketDiode(wan_available=False)
    for idx, ticker in enumerate(("VRTX-SIM", "SOLR-SIM", "ACME"), start=1):
        diode.ingest_tick(
            {
                "ticker": ticker,
                "last_bp": 10000 + idx,
                "bid_bp": 9995 + idx,
                "ask_bp": 10005 + idx,
                "volume_delta": 100 * idx,
                "headers": {"x-origin-host": "exchange.internal"},
            }
        )
    diode.set_wan_available(True)
    drained = diode.drain()

    with ReverseDiodeListener(diode) as listener:
        with socket.create_connection(("127.0.0.1", listener.tcp_port), timeout=1.0) as tcp_sock:
            tcp_sock.sendall(b"SELF_TEST_REVERSE_TCP")
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_sock:
            udp_sock.sendto(b"SELF_TEST_REVERSE_UDP", ("127.0.0.1", listener.udp_port))
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline and diode.metrics()["drop_count"] < 2:
            time.sleep(0.02)

    return {
        "status": "ok",
        "drained_count": len(drained),
        "metrics": diode.metrics(),
        "passed_reverse_packets": listener.passed_count,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Execute diode simulator CLI."""
    parser = argparse.ArgumentParser(description="On-premises one-way market-feed diode simulator")
    parser.add_argument("--self-test", action="store_true", help="Run local verification pass and exit")
    parser.add_argument("--serve", action="store_true", help="Run reverse-drop listener until interrupted")
    parser.add_argument("--host", default="127.0.0.1", help="Listener bind IP")
    args = parser.parse_args(argv)

    if args.serve:
        diode = OneWayMarketDiode()
        with ReverseDiodeListener(diode, host=args.host) as listener:
            print(json.dumps({"tcp_port": listener.tcp_port, "udp_port": listener.udp_port}), flush=True)
            try:
                while True:
                    time.sleep(0.5)
            except KeyboardInterrupt:
                return 0

    summary = run_self_test()
    print(json.dumps(summary), flush=True)
    return 0 if summary["metrics"]["drop_count"] >= 2 and summary["passed_reverse_packets"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
