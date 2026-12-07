"""Unidirectional market-feed diode enforcement and bounded 24h ring buffer."""

from __future__ import annotations

import json
import selectors
import socket
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

ALLOWED_TICKERS: tuple[str, ...] = ("VRTX-SIM", "SOLR-SIM", "ACME")
DIODE_SUBNET: str = "10.144.10.0/24"
ALLOWED_DEST_CIDRS: tuple[str, ...] = ("10.74.0.0/16", "10.75.0.0/16")
BUFFER_RETENTION_SECONDS: int = 86400
MAX_FRAME_BYTES: int = 65536

_ALLOWLIST_INPUT_KEYS: frozenset[str] = frozenset(
    {
        "schema_version",
        "stream_type",
        "arena",
        "ticker",
        "tick",
        "last_bp",
        "bid_bp",
        "ask_bp",
        "volume_delta",
        "ts_utc",
    }
)


def _format_utc(epoch_s: float) -> str:
    return datetime.fromtimestamp(epoch_s, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _validate_non_negative_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer")
    return value


@dataclass(frozen=True)
class SanitizedTick:
    """Allowlisted, header-stripped market tick safe for unidirectional egress."""

    schema_version: str
    stream_type: str
    seq_id: int
    arena: str
    ticker: str
    tick: dict[str, int]
    ts_utc: str
    epoch_s: float

    def to_wire_dict(self) -> dict[str, Any]:
        """Serialize strictly allowlisted tick fields without origin metadata."""
        return {
            "schema_version": self.schema_version,
            "stream_type": self.stream_type,
            "seq_id": self.seq_id,
            "arena": self.arena,
            "ticker": self.ticker,
            "tick": dict(self.tick),
            "ts_utc": self.ts_utc,
        }


class OneWayMarketDiode:
    """Simulates the on-premises one-way market-feed diode (10.144.10.0/24)."""

    def __init__(
        self,
        *,
        retention_seconds: int = BUFFER_RETENTION_SECONDS,
        max_buffer_items: int = 100_000,
        wan_available: bool = True,
    ) -> None:
        if retention_seconds <= 0:
            raise ValueError("retention_seconds must be positive")
        if max_buffer_items <= 0:
            raise ValueError("max_buffer_items must be positive")
        self.retention_seconds = retention_seconds
        self.max_buffer_items = max_buffer_items
        self._wan_available = bool(wan_available)
        self._lock = threading.Lock()
        self._buffer: deque[SanitizedTick] = deque(maxlen=max_buffer_items)
        self._next_seq_id = 1
        self._last_seq_id = 0
        self._forwarded_count = 0
        self._drop_count = 0
        self._drop_bytes = 0
        self._stripped_headers_count = 0

    def _evict_expired_locked(self, now_s: float) -> None:
        cutoff = now_s - self.retention_seconds
        while self._buffer and self._buffer[0].epoch_s < cutoff:
            self._buffer.popleft()

    @staticmethod
    def _count_stripped_fields(raw_tick: Mapping[str, Any]) -> int:
        stripped = 0
        for key, val in raw_tick.items():
            if key not in _ALLOWLIST_INPUT_KEYS:
                if key == "headers" and isinstance(val, Mapping):
                    stripped += max(1, len(val))
                else:
                    stripped += 1
        return stripped

    def ingest_tick(self, raw_tick: Mapping[str, Any], *, now_s: float | None = None) -> SanitizedTick:
        """Validate, strip origin headers, assign monotonic seq_id, and buffer for egress."""
        if not isinstance(raw_tick, Mapping):
            raise ValueError("raw_tick must be a mapping")
        ticker = raw_tick.get("ticker")
        if not isinstance(ticker, str) or ticker not in ALLOWED_TICKERS:
            raise ValueError(f"Unsupported ticker: {ticker!r}")
        arena = raw_tick.get("arena", ticker)
        if not isinstance(arena, str) or arena not in ALLOWED_TICKERS:
            raise ValueError(f"Unsupported arena: {arena!r}")

        tick_src = raw_tick.get("tick")
        if tick_src is not None:
            if not isinstance(tick_src, Mapping):
                raise ValueError("tick field must be a mapping")
            src = tick_src
        else:
            src = raw_tick

        tick_data = {
            "last_bp": _validate_non_negative_int(src.get("last_bp"), "last_bp"),
            "bid_bp": _validate_non_negative_int(src.get("bid_bp"), "bid_bp"),
            "ask_bp": _validate_non_negative_int(src.get("ask_bp"), "ask_bp"),
            "volume_delta": _validate_non_negative_int(src.get("volume_delta"), "volume_delta"),
        }
        if tick_data["bid_bp"] > tick_data["ask_bp"]:
            raise ValueError("bid_bp cannot exceed ask_bp")

        epoch_s = float(time.time() if now_s is None else now_s)
        ts_utc = raw_tick.get("ts_utc")
        if not isinstance(ts_utc, str) or not ts_utc:
            ts_utc = _format_utc(epoch_s)
        stripped_count = self._count_stripped_fields(raw_tick)

        with self._lock:
            self._evict_expired_locked(epoch_s)
            seq_id = self._next_seq_id
            frame = SanitizedTick(
                schema_version="v1",
                stream_type="ticker_only",
                seq_id=seq_id,
                arena=arena,
                ticker=ticker,
                tick=tick_data,
                ts_utc=ts_utc,
                epoch_s=epoch_s,
            )
            encoded = json.dumps(frame.to_wire_dict(), separators=(",", ":")).encode("utf-8")
            if len(encoded) > MAX_FRAME_BYTES:
                raise ValueError("Serialized frame exceeds 64 KB bound")
            self._next_seq_id += 1
            self._last_seq_id = seq_id
            self._stripped_headers_count += stripped_count
            self._buffer.append(frame)
            return frame

    def set_wan_available(self, available: bool) -> None:
        """Toggle simulated HA VPN WAN availability for brownout buffer tests."""
        with self._lock:
            self._wan_available = bool(available)

    def drain(
        self,
        sink: Callable[[dict[str, Any]], Any] | None = None,
        *,
        now_s: float | None = None,
    ) -> list[dict[str, Any]]:
        """Drain buffered ticks in strictly monotonic seq_id order when WAN is up."""
        epoch_s = float(time.time() if now_s is None else now_s)
        drained: list[dict[str, Any]] = []
        with self._lock:
            self._evict_expired_locked(epoch_s)
            if not self._wan_available:
                return drained
            while self._buffer:
                frame = self._buffer[0]
                wire = frame.to_wire_dict()
                if sink is not None:
                    sink(wire)
                self._buffer.popleft()
                self._forwarded_count += 1
                drained.append(wire)
        return drained

    def evaluate_reverse_packet(
        self,
        src_ip: str,
        dst_ip: str,
        dst_port: int,
        protocol: str = "TCP",
        payload: bytes = b"",
    ) -> str:
        """Unconditionally DROP all reverse packets traversing toward the diode."""
        _ = (src_ip, dst_ip, dst_port, protocol)
        with self._lock:
            self._drop_count += 1
            self._drop_bytes += len(payload)
        return "DROP"

    def metrics(self) -> dict[str, int]:
        """Return zero-PII operational counters for diode monitoring."""
        with self._lock:
            return {
                "forwarded_count": self._forwarded_count,
                "buffered_count": len(self._buffer),
                "drop_count": self._drop_count,
                "drop_bytes": self._drop_bytes,
                "stripped_headers_count": self._stripped_headers_count,
                "last_seq_id": self._last_seq_id,
            }


class ReverseDiodeListener:
    """Real localhost ephemeral TCP/UDP listener enforcing unconditional reverse DROP."""

    def __init__(
        self,
        diode: OneWayMarketDiode,
        host: str = "127.0.0.1",
        tcp_port: int = 0,
        udp_port: int = 0,
        on_forward_attempt: Callable[[bytes], None] | None = None,
    ) -> None:
        self.diode = diode
        self.host = host
        self._requested_tcp_port = tcp_port
        self._requested_udp_port = udp_port
        self._on_forward_attempt = on_forward_attempt
        self.passed_count: int = 0
        self.tcp_port: int = 0
        self.udp_port: int = 0
        self._tcp_sock: socket.socket | None = None
        self._udp_sock: socket.socket | None = None
        self._selector: selectors.BaseSelector | None = None
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> "ReverseDiodeListener":
        """Bind ephemeral TCP and UDP sockets and start reverse-drop enforcement loop."""
        self._stop_event.clear()
        tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        tcp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        tcp_sock.bind((self.host, self._requested_tcp_port))
        tcp_sock.listen(16)
        tcp_sock.setblocking(False)

        udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp_sock.bind((self.host, self._requested_udp_port))
        udp_sock.setblocking(False)

        self._tcp_sock = tcp_sock
        self._udp_sock = udp_sock
        self.tcp_port = tcp_sock.getsockname()[1]
        self.udp_port = udp_sock.getsockname()[1]

        sel = selectors.DefaultSelector()
        sel.register(tcp_sock, selectors.EVENT_READ, data="tcp")
        sel.register(udp_sock, selectors.EVENT_READ, data="udp")
        self._selector = sel

        self._thread = threading.Thread(target=self._serve_loop, daemon=True)
        self._thread.start()
        return self

    def _serve_loop(self) -> None:
        assert self._selector is not None
        while not self._stop_event.is_set():
            events = self._selector.select(timeout=0.05)
            for key, _ in events:
                if key.data == "tcp" and self._tcp_sock is not None:
                    try:
                        conn, addr = self._tcp_sock.accept()
                    except OSError:
                        continue
                    try:
                        conn.settimeout(0.05)
                        try:
                            payload = conn.recv(4096)
                        except OSError:
                            payload = b""
                        self.diode.evaluate_reverse_packet(
                            src_ip=addr[0],
                            dst_ip=self.host,
                            dst_port=self.tcp_port,
                            protocol="TCP",
                            payload=payload,
                        )
                    finally:
                        conn.close()
                elif key.data == "udp" and self._udp_sock is not None:
                    try:
                        payload, addr = self._udp_sock.recvfrom(4096)
                    except OSError:
                        continue
                    self.diode.evaluate_reverse_packet(
                        src_ip=addr[0],
                        dst_ip=self.host,
                        dst_port=self.udp_port,
                        protocol="UDP",
                        payload=payload,
                    )

    def stop(self) -> None:
        """Stop background listener and release sockets cleanly."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._selector is not None:
            self._selector.close()
            self._selector = None
        for sock in (self._tcp_sock, self._udp_sock):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
        self._tcp_sock = None
        self._udp_sock = None

    def __enter__(self) -> "ReverseDiodeListener":
        return self.start()

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.stop()
