"""Thread-safe <=50ms operator AI stop-button controller and four-role RBAC guard."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

VALID_STATES = frozenset({"ACTIVE", "HALTED"})
VALID_MODES = frozenset({"static_hint", "local_vllm"})
ALL_ROLES = frozenset(
    {
        "PUBLIC_RETAIL_LEARNER",
        "INSTITUTIONAL_COHORT_LEARNER",
        "INSTRUCTOR_SAFETY_MODERATOR",
        "PLATFORM_SRE_OPERATOR",
    }
)
STOP_TOGGLE_ROLE = "INSTRUCTOR_SAFETY_MODERATOR"
AUDIT_READ_ROLES = frozenset({"INSTRUCTOR_SAFETY_MODERATOR", "PLATFORM_SRE_OPERATOR"})


class AuthenticationError(PermissionError):
    """Raised when caller credentials are missing, malformed, or invalid (HTTP 401)."""


class AuthorizationError(PermissionError):
    """Raised when an authenticated caller lacks role or MFA authorization (HTTP 403)."""


class ControllerValidationError(ValueError):
    """Raised when stop-button toggle parameters violate schema bounds (HTTP 400)."""


@dataclass(frozen=True)
class CallerIdentity:
    """Authenticated caller identity evaluated against the four-role default-deny matrix."""

    actor_role: str
    opaque_session_token: str
    mfa_verified: bool = False
    authenticated: bool = True


@dataclass(frozen=True)
class StopStateSnapshot:
    """Immutable atomic snapshot of the AI stop-button control state."""

    state: str
    mode: str
    reason: str
    updated_by_role: str
    updated_by_token: str
    version: int
    updated_utc: str


@dataclass(frozen=True)
class StopReceipt:
    """Receipt returned after an atomic stop-button state transition."""

    state: str
    mode: str
    propagation_ms: float
    ts_utc: str
    version: int


@dataclass(frozen=True)
class DispatchDecision:
    """Lock-free evaluation result for concurrent AI inference workers."""

    allow_cloud_ai: bool
    fallback_route: str
    state: str
    mode: str
    decided_at_ns: int


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


class TokenManager:
    """HMAC-SHA256 bearer token issuer and verifier for four-role RBAC enforcement."""

    def __init__(self, secret_key: bytes | None = None) -> None:
        self._secret_key = secret_key if secret_key is not None else secrets.token_bytes(32)

    def issue_token(
        self,
        role: str,
        opaque_session_token: str,
        mfa_verified: bool = False,
    ) -> str:
        """Issue a signed bearer token carrying role, opaque subject token, and MFA flag."""
        if role not in ALL_ROLES:
            raise ValueError(f"Unsupported role: {role}")
        if not opaque_session_token.startswith("tok_"):
            raise ValueError("opaque_session_token must begin with 'tok_'")
        payload = json.dumps(
            {
                "role": role,
                "sub": opaque_session_token,
                "mfa": bool(mfa_verified),
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        payload_b64 = _b64url_encode(payload)
        sig = hmac.new(self._secret_key, payload_b64.encode("ascii"), hashlib.sha256).digest()
        return f"{payload_b64}.{_b64url_encode(sig)}"

    def verify_header(self, auth_header: str | None) -> CallerIdentity:
        """Parse and cryptographically verify an HTTP Authorization Bearer header."""
        if not auth_header or not isinstance(auth_header, str):
            raise AuthenticationError("Missing Authorization header")
        parts = auth_header.split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise AuthenticationError("Authorization header must use Bearer scheme")
        token = parts[1].strip()
        segments = token.split(".")
        if len(segments) != 2:
            raise AuthenticationError("Malformed bearer token")
        payload_b64, sig_b64 = segments
        expected_sig = hmac.new(self._secret_key, payload_b64.encode("ascii"), hashlib.sha256).digest()
        try:
            provided_sig = _b64url_decode(sig_b64)
        except Exception as exc:
            raise AuthenticationError("Invalid bearer token signature encoding") from exc
        if not hmac.compare_digest(expected_sig, provided_sig):
            raise AuthenticationError("Invalid bearer token signature")
        try:
            claims = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        except Exception as exc:
            raise AuthenticationError("Malformed bearer token claims") from exc
        role = claims.get("role")
        sub = claims.get("sub")
        mfa = claims.get("mfa")
        if (
            not isinstance(role, str)
            or role not in ALL_ROLES
            or not isinstance(sub, str)
            or not sub.startswith("tok_")
            or not isinstance(mfa, bool)
        ):
            raise AuthenticationError("Incomplete or invalid token claims")
        return CallerIdentity(
            actor_role=role,
            opaque_session_token=sub,
            mfa_verified=mfa,
            authenticated=True,
        )


def authorize_stop_toggle(caller: CallerIdentity) -> None:
    """Enforce default-deny: ONLY MFA-verified INSTRUCTOR_SAFETY_MODERATOR may toggle stop-button."""
    if not caller.authenticated or not caller.opaque_session_token:
        raise AuthenticationError("Authentication required")
    if caller.actor_role != STOP_TOGGLE_ROLE:
        raise AuthorizationError("Requires INSTRUCTOR_SAFETY_MODERATOR role")
    if not caller.mfa_verified:
        raise AuthorizationError("Requires MFA verification for stop-button control")


def authorize_admin_read(caller: CallerIdentity) -> None:
    """Enforce default-deny read access for MFA moderators and platform SRE operators."""
    if not caller.authenticated or not caller.opaque_session_token:
        raise AuthenticationError("Authentication required")
    if caller.actor_role not in AUDIT_READ_ROLES:
        raise AuthorizationError("Forbidden for learner roles")
    if caller.actor_role == STOP_TOGGLE_ROLE and not caller.mfa_verified:
        raise AuthorizationError("Moderator read requires MFA verification")


class StopButtonController:
    """Atomic <=50ms operator emergency stop-button controller with event broadcast."""

    def __init__(self, initial_mode: str = "static_hint") -> None:
        if initial_mode not in VALID_MODES:
            raise ControllerValidationError(f"Unsupported mode: {initial_mode}")
        self._snapshot = StopStateSnapshot(
            state="ACTIVE",
            mode=initial_mode,
            reason="Initial system startup",
            updated_by_role="PLATFORM_SRE_OPERATOR",
            updated_by_token="tok_system_init",
            version=1,
            updated_utc=_utc_now_iso(),
        )
        self._halted_event = threading.Event()
        self._write_lock = threading.Lock()
        self._subscribers: list[Callable[[StopStateSnapshot], None]] = []

    @property
    def snapshot(self) -> StopStateSnapshot:
        """Lock-free atomic read of the current immutable stop-button snapshot."""
        return self._snapshot

    def is_halted(self) -> bool:
        """Lock-free O(1) check indicating whether cloud AI dispatch is currently halted."""
        return self._halted_event.is_set()

    def subscribe(self, listener: Callable[[StopStateSnapshot], None]) -> None:
        """Register a listener invoked immediately upon every stop-button state transition."""
        with self._write_lock:
            self._subscribers.append(listener)

    def evaluate_ai_dispatch(self) -> DispatchDecision:
        """Lock-free pre-dispatch gate checked by concurrent AI coaching workers."""
        decided_ns = time.perf_counter_ns()
        snap = self._snapshot
        if snap.state == "ACTIVE":
            return DispatchDecision(
                allow_cloud_ai=True,
                fallback_route="VERTEX_AI_PRIMARY",
                state=snap.state,
                mode=snap.mode,
                decided_at_ns=decided_ns,
            )
        route = "ONPREM_VLLM" if snap.mode == "local_vllm" else "STATIC_HINT"
        return DispatchDecision(
            allow_cloud_ai=False,
            fallback_route=route,
            state=snap.state,
            mode=snap.mode,
            decided_at_ns=decided_ns,
        )

    def dispatch_paper_trade(self) -> bool:
        """Paper-trading order execution path remains unconditionally isolated from AI halt state."""
        return True

    def toggle(
        self,
        caller: CallerIdentity,
        state: str,
        mode: str,
        reason: str,
    ) -> StopReceipt:
        """Atomically flip ACTIVE <-> HALTED and broadcast transition within <=50ms."""
        authorize_stop_toggle(caller)
        if state not in VALID_STATES:
            raise ControllerValidationError(f"Invalid state: {state}")
        if mode not in VALID_MODES:
            raise ControllerValidationError(f"Invalid mode: {mode}")
        if not isinstance(reason, str) or not (1 <= len(reason.strip()) <= 500):
            raise ControllerValidationError("Reason must be between 1 and 500 characters")

        t0 = time.perf_counter()
        with self._write_lock:
            ts_utc = _utc_now_iso()
            next_snap = StopStateSnapshot(
                state=state,
                mode=mode,
                reason=reason.strip(),
                updated_by_role=caller.actor_role,
                updated_by_token=caller.opaque_session_token,
                version=self._snapshot.version + 1,
                updated_utc=ts_utc,
            )
            self._snapshot = next_snap
            if state == "HALTED":
                self._halted_event.set()
            else:
                self._halted_event.clear()
            listeners = tuple(self._subscribers)

        for listener in listeners:
            listener(next_snap)

        propagation_ms = round((time.perf_counter() - t0) * 1000.0, 4)
        return StopReceipt(
            state=next_snap.state,
            mode=next_snap.mode,
            propagation_ms=propagation_ms,
            ts_utc=ts_utc,
            version=next_snap.version,
        )
