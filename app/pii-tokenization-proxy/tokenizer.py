"""Deterministic on-premises PII tokenization, inbound detokenization, and log scrubbing."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import logging
import re
import secrets
import sys
import threading
from datetime import datetime, timezone
from typing import Any, Mapping

ALLOWED_CLOUD_CLASSIFICATION: str = "Tokenized / Redacted Context to Cloud"
OUTBOUND_MODE: str = "TOKENIZED_REDACTED_CONTEXT_ONLY"
ONPREM_PROXY_SUBNET = ipaddress.ip_network("10.144.20.0/24")
ONPREM_CORE_SUBNET = ipaddress.ip_network("10.144.0.0/16")

_TOKEN_PREFIX = "tok_cohort_"
_TOKEN_RE = re.compile(r"\btok_cohort_[0-9a-f]{12}\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_ID_RE = re.compile(r"\b(?:STU|NAT|SID|NID|ID)-[A-Z0-9-]{4,24}\b")
_ACCT_RE = re.compile(r"\b(?:INST-ACCT|ACCT|ACC|PORT)-[A-Z0-9-]{4,24}\b")
_NAME_CUE_RE = re.compile(r"\b(?:Student|Learner|My name is|Name:)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b")
_AUTH_RE = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-+/=]+")


class PiiTokenizationVault:
    """Thread-safe sovereign PII tokenization vault keeping Tier 3 identity on-premises."""

    def __init__(self, *, hmac_key: bytes | None = None) -> None:
        self._hmac_key = hmac_key if hmac_key is not None else secrets.token_bytes(32)
        self._lock = threading.Lock()
        self._forward: dict[str, dict[tuple[str, str], str]] = {}
        self._reverse: dict[str, dict[str, str]] = {}
        self._secrets: set[str] = set()

    def _mint_token_locked(self, session_id: str, pii_type: str, raw_value: str) -> str:
        session_fwd = self._forward.setdefault(session_id, {})
        session_rev = self._reverse.setdefault(session_id, {})
        key = (pii_type, raw_value)
        existing = session_fwd.get(key)
        if existing is not None:
            return existing
        payload = f"{session_id}:{pii_type}:{raw_value}".encode("utf-8")
        digest = hmac.new(self._hmac_key, payload, hashlib.sha256).hexdigest()[:12]
        token = f"{_TOKEN_PREFIX}{digest}"
        session_fwd[key] = token
        session_rev[token] = raw_value
        self._secrets.add(raw_value)
        return token

    def lookup_token(self, session_id: str, pii_type: str, raw_value: str) -> str | None:
        """Look up an existing opaque token for a session and PII value."""
        with self._lock:
            return self._forward.get(session_id, {}).get((pii_type, raw_value))

    def scrub_text(self, text: str) -> str:
        """Scrub all registered PII values, credentials, and PII patterns from log strings."""
        scrubbed = _AUTH_RE.sub(r"\1[REDACTED_CREDENTIAL]", text)
        with self._lock:
            known_secrets = sorted(self._secrets, key=len, reverse=True)
        for secret in known_secrets:
            if secret:
                scrubbed = scrubbed.replace(secret, "[REDACTED_PII]")
        scrubbed = _EMAIL_RE.sub("[REDACTED_EMAIL]", scrubbed)
        scrubbed = _ID_RE.sub("[REDACTED_ID]", scrubbed)
        scrubbed = _ACCT_RE.sub("[REDACTED_ACCT]", scrubbed)
        return scrubbed

    def tokenize_request(
        self,
        *,
        prompt: str,
        session_id: str,
        cohort_id: str = "cohort-default",
        pii_fields: Mapping[str, str] | None = None,
        logger: logging.Logger | None = None,
    ) -> dict[str, Any]:
        """Redact structured and free-text institutional PII into opaque session tokens."""
        if not isinstance(prompt, str) or not prompt:
            raise ValueError("prompt must be a non-empty string")
        if not isinstance(session_id, str) or not session_id:
            raise ValueError("session_id must be a non-empty string")

        redacted = prompt
        used_tokens: list[str] = []
        primary_token: str | None = None
        replacements: list[tuple[str, str]] = []

        with self._lock:
            if pii_fields:
                for pii_type, raw_val in pii_fields.items():
                    if not isinstance(raw_val, str) or not raw_val:
                        continue
                    tok = self._mint_token_locked(session_id, str(pii_type), raw_val)
                    replacements.append((raw_val, tok))
                    if tok not in used_tokens:
                        used_tokens.append(tok)
                    if primary_token is None and pii_type in ("student_name", "national_id", "student_id", "email"):
                        primary_token = tok

            for raw_val, tok in sorted(replacements, key=lambda item: len(item[0]), reverse=True):
                redacted = redacted.replace(raw_val, tok)

            for pattern, pii_type in (
                (_EMAIL_RE, "email"),
                (_ACCT_RE, "account_ref"),
                (_ID_RE, "national_id"),
            ):
                def _sub_match(match: re.Match[str], pt: str = pii_type) -> str:
                    val = match.group(0)
                    if val.startswith(_TOKEN_PREFIX):
                        return val
                    tok = self._mint_token_locked(session_id, pt, val)
                    if tok not in used_tokens:
                        used_tokens.append(tok)
                    return tok

                redacted = pattern.sub(_sub_match, redacted)

            def _sub_name(match: re.Match[str]) -> str:
                full = match.group(0)
                name_val = match.group(1)
                if name_val.startswith(_TOKEN_PREFIX):
                    return full
                tok = self._mint_token_locked(session_id, "student_name", name_val)
                if tok not in used_tokens:
                    used_tokens.append(tok)
                return full.replace(name_val, tok, 1)

            redacted = _NAME_CUE_RE.sub(_sub_name, redacted)

            if primary_token is None:
                primary_token = used_tokens[0] if used_tokens else self._mint_token_locked(
                    session_id, "learner", session_id
                )

            session_secrets = [v for (_, v) in self._forward.get(session_id, {}) if v]
            for secret in sorted(session_secrets, key=len, reverse=True):
                if secret in redacted:
                    tok = self._mint_token_locked(session_id, "redacted", secret)
                    redacted = redacted.replace(secret, tok)
                    if tok not in used_tokens:
                        used_tokens.append(tok)

        envelope = {
            "classification": ALLOWED_CLOUD_CLASSIFICATION,
            "outbound_mode": OUTBOUND_MODE,
            "raw_pii_egress": 0,
            "session_id": session_id,
            "cohort_id": cohort_id,
            "learner_token": primary_token,
            "tokenized_prompt": redacted,
            "token_refs": sorted(set(used_tokens)),
        }

        if logger is not None:
            logger.info(
                "Tokenized outbound prompt session=%s cohort=%s learner_token=%s token_count=%d",
                session_id,
                cohort_id,
                primary_token,
                len(envelope["token_refs"]),
            )
        return envelope

    def detokenize_inbound(
        self,
        text: str,
        *,
        session_id: str,
        logger: logging.Logger | None = None,
    ) -> dict[str, Any]:
        """Restore opaque tokens strictly on the inbound on-premises return path."""
        if not isinstance(text, str):
            raise ValueError("text must be a string")
        if not isinstance(session_id, str) or not session_id:
            raise ValueError("session_id must be a non-empty string")

        with self._lock:
            rev_map = dict(self._reverse.get(session_id, {}))

        restored_count = 0

        def _replace(match: re.Match[str]) -> str:
            nonlocal restored_count
            tok = match.group(0)
            if tok in rev_map:
                restored_count += 1
                return rev_map[tok]
            return tok

        restored_text = _TOKEN_RE.sub(_replace, text)
        if logger is not None:
            logger.info(
                "Inbound detokenization completed session=%s restored_count=%d",
                session_id,
                restored_count,
            )
        return {
            "session_id": session_id,
            "detokenized_text": restored_text,
            "restored_count": restored_count,
        }


class ScrubbingLogFormatter(logging.Formatter):
    """Structured JSON formatter that scrubs raw PII and credentials from log records."""

    def __init__(self, vault: PiiTokenizationVault | None = None) -> None:
        super().__init__()
        self._vault = vault

    def format(self, record: logging.LogRecord) -> str:
        raw_msg = record.getMessage()
        if self._vault is not None:
            clean_msg = self._vault.scrub_text(raw_msg)
        else:
            clean_msg = _AUTH_RE.sub(r"\1[REDACTED_CREDENTIAL]", raw_msg)
            clean_msg = _EMAIL_RE.sub("[REDACTED_EMAIL]", clean_msg)
            clean_msg = _ID_RE.sub("[REDACTED_ID]", clean_msg)
            clean_msg = _ACCT_RE.sub("[REDACTED_ACCT]", clean_msg)

        payload = {
            "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "message": clean_msg,
        }
        return json.dumps(payload, separators=(",", ":"))


def configure_proxy_logger(
    name: str = "pii_tokenization_proxy",
    *,
    stream: Any = None,
    vault: PiiTokenizationVault | None = None,
) -> logging.Logger:
    """Create or reset a zero-PII structured proxy logger."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.handlers.clear()
    handler = logging.StreamHandler(sys.stderr if stream is None else stream)
    handler.setFormatter(ScrubbingLogFormatter(vault=vault))
    logger.addHandler(handler)
    return logger
