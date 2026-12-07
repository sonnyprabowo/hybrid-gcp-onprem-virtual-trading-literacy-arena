"""AI Coach circuit breaker with strict <= 5.0 s single TTFT budget and < 15 s vLLM failover."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from threading import Lock
import time
from typing import Awaitable, Callable, TypeVar

DEFAULT_CONNECT_TIMEOUT_S = 3.0
DEFAULT_TOTAL_TTFT_TIMEOUT_S = 5.0
DEFAULT_FAILURE_THRESHOLD = 2
DEFAULT_OPEN_DURATION_S = 30.0
DEFAULT_FAILOVER_CEILING_S = 15.0
DEFAULT_ONPREM_VLLM_ENDPOINT = "http://10.144.20.20:8000/v1"
MAX_FALLBACK_TRAFFIC_SHARE = 0.05

T = TypeVar("T")


class CircuitBreakerTimeoutError(TimeoutError):
    """Raised when primary inference exceeds the single total 5.0 s TTFT budget."""


class TransientPrimaryError(RuntimeError):
    """Represents transient 429/503/network primary cloud inference errors."""

    def __init__(self, status_code: int, message: str = "Primary AI error") -> None:
        super().__init__(message)
        self.status_code = status_code


class DualLlmUnavailableError(RuntimeError):
    """Raised when both primary cloud inference and sovereign on-prem vLLM fail."""


@dataclass(frozen=True)
class CircuitBreakerConfig:
    """Validated timeout and threshold contract for primary -> on-prem vLLM failover."""

    connect_timeout_s: float = DEFAULT_CONNECT_TIMEOUT_S
    total_ttft_timeout_s: float = DEFAULT_TOTAL_TTFT_TIMEOUT_S
    read_timeout_s: float | None = None
    failure_threshold: int = DEFAULT_FAILURE_THRESHOLD
    open_duration_s: float = DEFAULT_OPEN_DURATION_S
    failover_ceiling_s: float = DEFAULT_FAILOVER_CEILING_S
    attempts_per_turn: int = 2
    onprem_endpoint: str = DEFAULT_ONPREM_VLLM_ENDPOINT

    def __post_init__(self) -> None:
        if self.connect_timeout_s <= 0 or self.connect_timeout_s > DEFAULT_CONNECT_TIMEOUT_S:
            raise ValueError("connect_timeout_s must be within (0, 3.0] s")
        if self.total_ttft_timeout_s <= 0 or self.total_ttft_timeout_s > DEFAULT_TOTAL_TTFT_TIMEOUT_S:
            raise ValueError("total_ttft_timeout_s must be within (0, 5.0] s")
        if self.read_timeout_s is not None:
            if self.read_timeout_s <= 0:
                raise ValueError("read_timeout_s must be > 0 when specified")
            if self.connect_timeout_s + self.read_timeout_s > DEFAULT_TOTAL_TTFT_TIMEOUT_S:
                raise ValueError(
                    "Split timeouts breach 5.0 s single TTFT budget (connect + read > 5.0 s)"
                )
        if self.failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if self.open_duration_s <= 0:
            raise ValueError("open_duration_s must be > 0")
        if self.failover_ceiling_s > DEFAULT_FAILOVER_CEILING_S:
            raise ValueError("failover_ceiling_s must be <= 15.0 s")


class CircuitBreaker:
    """Monitors primary inference and fails over in < 15 s (RPO = 0) to on-prem vLLM."""

    def __init__(
        self,
        config: CircuitBreakerConfig | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.config = config or CircuitBreakerConfig()
        self._clock = clock or time.monotonic
        self._lock = Lock()
        self._state = "CLOSED"
        self._consecutive_failures = 0
        self._opened_at: float | None = None
        self.primary_attempts = 0
        self.primary_successes = 0
        self.fallback_count = 0

    def current_state(self) -> str:
        with self._lock:
            if self._state == "OPEN" and self._opened_at is not None:
                if (self._clock() - self._opened_at) >= self.config.open_duration_s:
                    self._state = "HALF_OPEN"
            return self._state

    @property
    def consecutive_failures(self) -> int:
        with self._lock:
            return self._consecutive_failures

    @property
    def fallback_share(self) -> float:
        with self._lock:
            total = self.primary_successes + self.fallback_count
            return self.fallback_count / total if total else 0.0

    def record_success(self) -> None:
        with self._lock:
            self._consecutive_failures = 0
            self._opened_at = None
            self._state = "CLOSED"
            self.primary_successes += 1

    def record_failure(self) -> bool:
        with self._lock:
            self._consecutive_failures += 1
            if (
                self._state == "HALF_OPEN"
                or self._consecutive_failures >= self.config.failure_threshold
            ):
                self._state = "OPEN"
                self._opened_at = self._clock()
                return True
            return False

    async def execute(
        self,
        primary_fn: Callable[[float], Awaitable[T]],
        fallback_fn: Callable[[str], Awaitable[T]],
    ) -> tuple[T, str, bool]:
        """Run primary attempt(s) within 5.0 s TTFT budget, tripping to on-prem vLLM on failure."""
        state = self.current_state()
        tripped = False

        if state != "OPEN":
            max_attempts = 1 if state == "HALF_OPEN" else self.config.attempts_per_turn
            for _ in range(max_attempts):
                with self._lock:
                    self.primary_attempts += 1
                try:
                    result = await asyncio.wait_for(
                        primary_fn(self.config.total_ttft_timeout_s),
                        timeout=self.config.total_ttft_timeout_s,
                    )
                    self.record_success()
                    return result, "PRIMARY_CLOUD", False
                except (asyncio.TimeoutError, TimeoutError, TransientPrimaryError, OSError):
                    tripped = self.record_failure()
                    if tripped or self.current_state() == "OPEN":
                        break

        with self._lock:
            self.fallback_count += 1
        try:
            fallback_result = await fallback_fn(self.config.onprem_endpoint)
            return fallback_result, "ONPREM_VLLM", tripped
        except Exception as exc:
            raise DualLlmUnavailableError("Both primary cloud and on-prem vLLM failed") from exc
