"""Tests for the on-premises one-way market-feed diode simulator."""

from __future__ import annotations

import importlib.util
import socket
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DIODE_DIR = REPO_ROOT / "local-companion" / "diode-sim"


def _load_diode_package():
    assert (DIODE_DIR / "__init__.py").is_file(), f"Missing {DIODE_DIR / '__init__.py'}"
    assert (DIODE_DIR / "diode.py").is_file(), f"Missing {DIODE_DIR / 'diode.py'}"
    assert (DIODE_DIR / "main.py").is_file(), f"Missing {DIODE_DIR / 'main.py'}"
    spec = importlib.util.spec_from_file_location(
        "diode_sim",
        DIODE_DIR / "__init__.py",
        submodule_search_locations=[str(DIODE_DIR)],
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["diode_sim"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_ingest_strips_origin_headers_and_assigns_monotonic_seq_id() -> None:
    pkg = _load_diode_package()
    diode = pkg.OneWayMarketDiode(wan_available=False)

    raw_ticks = [
        {
            "ticker": "VRTX-SIM",
            "last_bp": 10245,
            "bid_bp": 10240,
            "ask_bp": 10250,
            "volume_delta": 850,
            "headers": {"x-origin-host": "feed.internal", "authorization": "secret-token"},
            "origin_ip": "10.144.10.99",
            "x_broker_account": "ACCT-INTERNAL-1",
        },
        {
            "ticker": "SOLR-SIM",
            "tick": {"last_bp": 5420, "bid_bp": 5415, "ask_bp": 5425, "volume_delta": 120},
            "source_ip": "10.144.10.88",
            "credentials": "raw-cred",
        },
        {
            "ticker": "ACME",
            "last_bp": 3100,
            "bid_bp": 3095,
            "ask_bp": 3105,
            "volume_delta": 40,
        },
    ]

    emitted = [diode.ingest_tick(item, now_s=1000.0 + idx).to_wire_dict() for idx, item in enumerate(raw_ticks)]
    assert [frame["seq_id"] for frame in emitted] == [1, 2, 3]
    assert [frame["ticker"] for frame in emitted] == ["VRTX-SIM", "SOLR-SIM", "ACME"]

    for frame in emitted:
        serialized = repr(frame).lower()
        for sensitive_key in (
            "headers",
            "origin_ip",
            "source_ip",
            "authorization",
            "credentials",
            "x_broker_account",
            "x-origin-host",
            "secret-token",
        ):
            assert sensitive_key not in serialized

    assert diode.metrics()["stripped_headers_count"] >= 4


def test_rejects_unapproved_tickers_and_negative_prices() -> None:
    pkg = _load_diode_package()
    diode = pkg.OneWayMarketDiode()

    with pytest.raises(ValueError):
        diode.ingest_tick({"ticker": "UNKNOWN-EX", "last_bp": 100, "bid_bp": 99, "ask_bp": 101, "volume_delta": 1})

    with pytest.raises(ValueError):
        diode.ingest_tick({"ticker": "VRTX-SIM", "last_bp": -10, "bid_bp": 99, "ask_bp": 101, "volume_delta": 1})


def test_wan_brownout_24h_ring_buffer_drain_zero_drops_and_ttl_eviction() -> None:
    pkg = _load_diode_package()
    diode = pkg.OneWayMarketDiode(retention_seconds=86400, max_buffer_items=1000, wan_available=False)

    t0 = 1_700_000_000.0
    for idx in range(5):
        diode.ingest_tick(
            {"ticker": "VRTX-SIM", "last_bp": 1000 + idx, "bid_bp": 999, "ask_bp": 1001, "volume_delta": 10},
            now_s=t0 + idx * 3600.0,
        )

    assert diode.drain(now_s=t0 + 18000.0) == []
    assert diode.metrics()["buffered_count"] == 5

    diode.set_wan_available(True)
    published: list[dict] = []
    drained = diode.drain(sink=published.append, now_s=t0 + 20000.0)
    assert len(drained) == 5
    assert [item["seq_id"] for item in published] == [1, 2, 3, 4, 5]
    assert diode.metrics()["buffered_count"] == 0
    assert diode.metrics()["forwarded_count"] == 5

    diode.set_wan_available(False)
    diode.ingest_tick(
        {"ticker": "ACME", "last_bp": 2000, "bid_bp": 1995, "ask_bp": 2005, "volume_delta": 5},
        now_s=t0,
    )
    diode.ingest_tick(
        {"ticker": "SOLR-SIM", "last_bp": 3000, "bid_bp": 2995, "ask_bp": 3005, "volume_delta": 8},
        now_s=t0 + 86401.0,
    )
    diode.set_wan_available(True)
    after_ttl = diode.drain(now_s=t0 + 86401.0)
    assert len(after_ttl) == 1
    assert after_ttl[0]["ticker"] == "SOLR-SIM"


def test_reverse_packet_evaluation_unconditional_drop() -> None:
    pkg = _load_diode_package()
    diode = pkg.OneWayMarketDiode()

    for proto in ("TCP", "UDP"):
        verdict = diode.evaluate_reverse_packet(
            src_ip="10.74.1.25",
            dst_ip="10.144.10.10",
            dst_port=9092,
            protocol=proto,
            payload=b"ORDER_ROUTE_PROBE",
        )
        assert verdict == "DROP"

    assert diode.metrics()["drop_count"] == 2


def test_adversarial_localhost_ephemeral_socket_reverse_probes_dropped() -> None:
    pkg = _load_diode_package()
    diode = pkg.OneWayMarketDiode()
    forwarded_reverse: list[bytes] = []

    with pkg.ReverseDiodeListener(diode, on_forward_attempt=forwarded_reverse.append) as listener:
        assert listener.tcp_port > 0
        assert listener.udp_port > 0

        for idx in range(3):
            with socket.create_connection(("127.0.0.1", listener.tcp_port), timeout=1.0) as tcp_sock:
                tcp_sock.settimeout(0.3)
                tcp_sock.sendall(f"REVERSE_TCP_ORDER_{idx}".encode("utf-8"))
                try:
                    resp = tcp_sock.recv(1024)
                except OSError:
                    resp = b""
                assert resp == b""

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_sock:
            udp_sock.settimeout(0.15)
            for idx in range(3):
                udp_sock.sendto(f"REVERSE_UDP_PROBE_{idx}".encode("utf-8"), ("127.0.0.1", listener.udp_port))
                with pytest.raises(socket.timeout):
                    udp_sock.recvfrom(1024)

        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and diode.metrics()["drop_count"] < 6:
            time.sleep(0.02)

    assert len(forwarded_reverse) == 0
    assert listener.passed_count == 0
    assert diode.metrics()["drop_count"] == 6


def test_diode_main_self_test_entrypoint() -> None:
    _load_diode_package()
    from diode_sim import main as diode_main

    exit_code = diode_main.main(["--self-test"])
    assert exit_code == 0
