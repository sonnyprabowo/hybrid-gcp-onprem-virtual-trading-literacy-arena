"""Append-only 36-month tamper-evident SHA-256 WORM audit store with strict zero-PII guards."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import jsonschema
from dateutil.relativedelta import relativedelta

RETENTION_MONTHS = 36
GENESIS_HASH = "0" * 64

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_SSN_RE = re.compile(r"(?:^|[^0-9])\d{3}-\d{2}-\d{4}(?:$|[^0-9])")
_NATIONAL_ID_RE = re.compile(r"(?:^|[^A-Za-z0-9])(?:NID|SSN|NATID)[-_:]?\d{4,}(?:$|[^0-9])", re.IGNORECASE)
_BEARER_OR_JWT_RE = re.compile(
    r"(?:(?:^|[^A-Za-z0-9])Bearer[\s_]+[A-Za-z0-9._-]{6,}|(?:^|[^A-Za-z0-9])eyJ[A-Za-z0-9_-]{8,})",
    re.IGNORECASE,
)

_FORBIDDEN_PII_KEYS = frozenset(
    {
        "student_name",
        "full_name",
        "first_name",
        "last_name",
        "email",
        "email_address",
        "ssn",
        "national_id",
        "student_id",
        "phone",
        "phone_number",
        "account_number",
        "raw_prompt",
        "authorization",
        "password",
        "secret",
    }
)


class WormImmutabilityError(PermissionError):
    """Raised on any attempt to mutate, tamper with, or prematurely delete a WORM audit record."""


class PiiViolationError(ValueError):
    """Raised when raw PII or bearer credential material is detected in an audit payload."""


class AuditValidationError(ValueError):
    """Raised when an audit record fails contract schema or 36-month retention validation."""


@dataclass(frozen=True)
class WormEnvelope:
    """Tamper-evident hash-chained wrapper persisted around a schema-validated audit record."""

    seq: int
    prev_hash: str
    record_hash: str
    chain_hash: str
    record: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "prev_hash": self.prev_hash,
            "record_hash": self.record_hash,
            "chain_hash": self.chain_hash,
            "record": self.record,
        }


def canonical_json(payload: dict[str, Any]) -> str:
    """Serialize dictionary deterministically for cryptographic hashing."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(text: str) -> str:
    """Return lowercase hex SHA-256 digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hash_prompt(prompt_text: str) -> str:
    """Convert raw prompt or reason text into its SHA-256 hex digest prior to audit logging."""
    return sha256_hex(prompt_text)


def parse_utc(ts_utc: str) -> datetime:
    """Parse an ISO-8601 UTC timestamp string into an aware UTC datetime."""
    if not isinstance(ts_utc, str) or not ts_utc:
        raise AuditValidationError("Timestamp must be a non-empty ISO-8601 string")
    normalized = ts_utc[:-1] + "+00:00" if ts_utc.endswith("Z") else ts_utc
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise AuditValidationError(f"Invalid ISO-8601 timestamp: {ts_utc}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_retention_until_utc(ts_utc: str, months: int = RETENTION_MONTHS) -> str:
    """Return the minimum UTC expiration timestamp `months` calendar months after `ts_utc`."""
    dt = parse_utc(ts_utc) + relativedelta(months=months)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def assert_zero_pii(payload: Any, path: str = "") -> None:
    """Recursively verify that no raw PII fields, emails, SSNs, national IDs, or tokens exist."""
    if isinstance(payload, dict):
        if payload.get("raw_pii_present") not in (None, False):
            raise PiiViolationError("raw_pii_present must be false")
        for key, value in payload.items():
            key_lower = str(key).lower()
            if key_lower in _FORBIDDEN_PII_KEYS:
                raise PiiViolationError(f"Forbidden PII field detected: {key}")
            sub_path = f"{path}.{key}" if path else str(key)
            assert_zero_pii(value, sub_path)
        return
    if isinstance(payload, list):
        for idx, item in enumerate(payload):
            assert_zero_pii(item, f"{path}[{idx}]")
        return
    if isinstance(payload, str):
        if _EMAIL_RE.search(payload):
            raise PiiViolationError(f"Email pattern rejected at {path or 'root'}")
        if _SSN_RE.search(payload):
            raise PiiViolationError(f"SSN pattern rejected at {path or 'root'}")
        if _NATIONAL_ID_RE.search(payload):
            raise PiiViolationError(f"National ID pattern rejected at {path or 'root'}")
        if _BEARER_OR_JWT_RE.search(payload):
            raise PiiViolationError(f"Bearer/JWT token pattern rejected at {path or 'root'}")


def _default_schema_path() -> Path:
    return Path(__file__).resolve().parents[2] / "contracts" / "audit-worm-v1.json"


class WormAuditStore:
    """Append-only 36-month WORM audit log with SHA-256 hash chaining and zero-PII enforcement."""

    def __init__(
        self,
        schema_path: Path | str | None = None,
        storage_path: Path | str | None = None,
    ) -> None:
        resolved_schema = Path(schema_path) if schema_path is not None else _default_schema_path()
        schema_obj = json.loads(resolved_schema.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema_obj)
        self._validator = jsonschema.Draft202012Validator(schema_obj)
        self._storage_path = Path(storage_path) if storage_path is not None else None
        self._lock = threading.Lock()
        self._entries: list[WormEnvelope] = []
        if self._storage_path is not None and self._storage_path.exists():
            self._load_from_disk()

    def _load_from_disk(self) -> None:
        assert self._storage_path is not None
        loaded: list[WormEnvelope] = []
        raw_lines = self._storage_path.read_text(encoding="utf-8").splitlines()
        for line in raw_lines:
            if not line.strip():
                continue
            item = json.loads(line)
            loaded.append(
                WormEnvelope(
                    seq=int(item["seq"]),
                    prev_hash=str(item["prev_hash"]),
                    record_hash=str(item["record_hash"]),
                    chain_hash=str(item["chain_hash"]),
                    record=dict(item["record"]),
                )
            )
        self._entries = loaded

    def _validate_record(self, record: dict[str, Any]) -> None:
        if not isinstance(record, dict):
            raise AuditValidationError("Audit record must be a JSON object")
        assert_zero_pii(record)
        try:
            self._validator.validate(record)
        except jsonschema.ValidationError as exc:
            raise AuditValidationError(f"Audit schema validation failed: {exc.message}") from exc

        if record.get("raw_pii_present") is not False:
            raise PiiViolationError("raw_pii_present must be false")
        if record.get("retention_months") != RETENTION_MONTHS:
            raise AuditValidationError("retention_months must equal 36")

        ts_dt = parse_utc(record["ts_utc"])
        until_dt = parse_utc(record["retention_until_utc"])
        min_until_dt = ts_dt + relativedelta(months=RETENTION_MONTHS)
        if until_dt < min_until_dt:
            raise AuditValidationError("retention_until_utc must be at least 36 months after ts_utc")

    def append(self, record: dict[str, Any]) -> WormEnvelope:
        """Validate zero-PII and contract rules, then append a hash-chained WORM envelope."""
        self._validate_record(record)
        copied_record = json.loads(canonical_json(record))
        record_hash = sha256_hex(canonical_json(copied_record))

        with self._lock:
            prev_hash = self._entries[-1].chain_hash if self._entries else GENESIS_HASH
            seq = len(self._entries) + 1
            chain_hash = sha256_hex(f"{prev_hash}:{record_hash}")
            envelope = WormEnvelope(
                seq=seq,
                prev_hash=prev_hash,
                record_hash=record_hash,
                chain_hash=chain_hash,
                record=copied_record,
            )
            if self._storage_path is not None:
                self._storage_path.parent.mkdir(parents=True, exist_ok=True)
                with self._storage_path.open("a", encoding="utf-8", newline="\n") as fh:
                    fh.write(json.dumps(envelope.to_dict(), separators=(",", ":")) + "\n")
            self._entries.append(envelope)
            return envelope

    def update(self, audit_id: str, patch: dict[str, Any]) -> None:
        """Unconditionally reject updates to preserve WORM immutability."""
        raise WormImmutabilityError(
            f"WORM audit record '{audit_id}' is immutable; updates are prohibited ({len(patch)} fields rejected)"
        )

    def delete(self, audit_id: str, now_utc: datetime | None = None) -> bool:
        """Reject deletion prior to 36-month expiry; allow purge strictly after retention_until_utc."""
        check_time = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        with self._lock:
            target_idx: int | None = None
            for idx, env in enumerate(self._entries):
                if env.record.get("audit_id") == audit_id:
                    target_idx = idx
                    break
            if target_idx is None:
                return False

            until_dt = parse_utc(self._entries[target_idx].record["retention_until_utc"])
            if check_time < until_dt:
                raise WormImmutabilityError(
                    f"Cannot delete WORM audit record '{audit_id}' prior to retention expiry {until_dt.isoformat()}"
                )

            remaining_records = [env.record for i, env in enumerate(self._entries) if i != target_idx]
            rebuilt: list[WormEnvelope] = []
            prev = GENESIS_HASH
            for idx, rec in enumerate(remaining_records, start=1):
                r_hash = sha256_hex(canonical_json(rec))
                c_hash = sha256_hex(f"{prev}:{r_hash}")
                rebuilt.append(WormEnvelope(seq=idx, prev_hash=prev, record_hash=r_hash, chain_hash=c_hash, record=rec))
                prev = c_hash
            self._entries = rebuilt
            if self._storage_path is not None:
                text = "".join(json.dumps(env.to_dict(), separators=(",", ":")) + "\n" for env in rebuilt)
                self._storage_path.write_text(text, encoding="utf-8")
            return True

    def verify_chain(self) -> bool:
        """Recompute and verify every SHA-256 link from genesis; raise WormImmutabilityError on tampering."""
        with self._lock:
            expected_prev = GENESIS_HASH
            for expected_seq, env in enumerate(self._entries, start=1):
                if env.seq != expected_seq or env.prev_hash != expected_prev:
                    raise WormImmutabilityError(f"WORM chain linkage broken at seq={env.seq}")
                try:
                    self._validate_record(env.record)
                except (AuditValidationError, PiiViolationError) as exc:
                    raise WormImmutabilityError(f"WORM record invalid at seq={env.seq}: {exc}") from exc
                expected_record_hash = sha256_hex(canonical_json(env.record))
                if env.record_hash != expected_record_hash:
                    raise WormImmutabilityError(f"WORM record hash tampered at seq={env.seq}")
                expected_chain_hash = sha256_hex(f"{expected_prev}:{expected_record_hash}")
                if env.chain_hash != expected_chain_hash:
                    raise WormImmutabilityError(f"WORM chain hash tampered at seq={env.seq}")
                expected_prev = expected_chain_hash
            return True

    def list_entries(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return bounded WORM audit entries up to `limit` (1..100)."""
        if limit < 1 or limit > 100:
            raise ValueError("limit must be between 1 and 100")
        with self._lock:
            return [env.to_dict() for env in self._entries[-limit:]]
