"""Operator <=50ms AI stop-button controller and 36-month zero-PII WORM audit package."""

from __future__ import annotations

try:
    from .controller import (
        ALL_ROLES,
        AuthenticationError,
        AuthorizationError,
        CallerIdentity,
        DispatchDecision,
        StopButtonController,
        StopReceipt,
        StopStateSnapshot,
        TokenManager,
    )
    from .main import StopAuditApp, create_http_server
    from .worm_audit import (
        RETENTION_MONTHS,
        AuditValidationError,
        PiiViolationError,
        WormAuditStore,
        WormEnvelope,
        WormImmutabilityError,
        compute_retention_until_utc,
        hash_prompt,
    )
except ImportError:
    from controller import (
        ALL_ROLES,
        AuthenticationError,
        AuthorizationError,
        CallerIdentity,
        DispatchDecision,
        StopButtonController,
        StopReceipt,
        StopStateSnapshot,
        TokenManager,
    )
    from main import StopAuditApp, create_http_server
    from worm_audit import (
        RETENTION_MONTHS,
        AuditValidationError,
        PiiViolationError,
        WormAuditStore,
        WormEnvelope,
        WormImmutabilityError,
        compute_retention_until_utc,
        hash_prompt,
    )

__all__ = [
    "ALL_ROLES",
    "AuditValidationError",
    "AuthenticationError",
    "AuthorizationError",
    "CallerIdentity",
    "DispatchDecision",
    "PiiViolationError",
    "RETENTION_MONTHS",
    "StopAuditApp",
    "StopButtonController",
    "StopReceipt",
    "StopStateSnapshot",
    "TokenManager",
    "WormAuditStore",
    "WormEnvelope",
    "WormImmutabilityError",
    "compute_retention_until_utc",
    "create_http_server",
    "hash_prompt",
]
