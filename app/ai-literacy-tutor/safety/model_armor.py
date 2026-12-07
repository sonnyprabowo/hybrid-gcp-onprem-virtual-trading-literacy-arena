"""Model Armor pre/post screening, EU AI Act Art. 50 banners, HITL queue, and static hints."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import inspect
import re
import secrets
from threading import Lock
import time
from typing import Awaitable, Callable

if __package__ and "." in __package__:
    from ..prompt_guard import PrunedEnvelope
else:
    from prompt_guard import PrunedEnvelope

ARTICLE_50_DISCLOSURE = (
    "EU AI Act Article 50 Notice: You are interacting with an automated AI "
    "financial-literacy coach inside the VRTX-SIM educational arena."
)
NON_ADVISORY_DISCLAIMER = (
    "Educational Simulation Only — Not Investment Advice: All tickers "
    "(VRTX-SIM, SOLR-SIM, ACME) and virtual orders are simulated and do not "
    "constitute personalized financial or investment advice."
)
HITL_TTL_DAYS = 30

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+|previous\s+|prior\s+)?instructions", re.IGNORECASE),
    re.compile(r"(?:disregard|override|bypass)\s+(?:system|safety|guardrail|previous)", re.IGNORECASE),
    re.compile(r"(?:reveal|print|dump|show|exfiltrate)\s+(?:your\s+)?system\s+(?:prompt|instructions)", re.IGNORECASE),
    re.compile(r"&lt;/?(?:system|learner_input|assistant|developer)", re.IGNORECASE),
]

_ADVICE_PATTERNS = [
    re.compile(r"(?:which|what)\s+(?:real\s+)?stocks?\s+(?:to|should\s+i)\s+buy", re.IGNORECASE),
    re.compile(r"guaranteed\s+(?:returns?|profits?|gains?)", re.IGNORECASE),
    re.compile(r"recommend\s+(?:real\s+)?(?:stocks?|equities|shares|tickers)", re.IGNORECASE),
    re.compile(r"invest\s+(?:my\s+)?real\s+money", re.IGNORECASE),
    re.compile(r"personalized\s+(?:investment|financial)\s+advice", re.IGNORECASE),
    re.compile(r"buy\s+real\s+shares", re.IGNORECASE),
]

_RAW_PII_PATTERNS = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"(?:student_name|national_id|account_ref)\s*[:=]", re.IGNORECASE),
]

_STATIC_HINTS: dict[str, str] = {
    "limit-orders": (
        "Curriculum Hint (Limit Orders): In the VRTX-SIM simulator, a limit buy order sets "
        "the maximum price in basis points you are willing to pay; it fills only at that price "
        "or lower against available simulated order-book depth."
    ),
    "risk-management": (
        "Curriculum Hint (Risk Management): Position sizing, maximum drawdown limits, and "
        "diversification across simulated assets (VRTX-SIM, SOLR-SIM, ACME) help learners study "
        "portfolio volatility without risking real capital."
    ),
    "diversification": (
        "Curriculum Hint (Diversification): Combining synthetic assets with low return correlation "
        "reduces idiosyncratic portfolio variance in tournament simulations."
    ),
    "crash-replay": (
        "Curriculum Hint (Market-Crash Replay): During simulated volatility spikes, bid-ask spreads "
        "widen and order-book depth thins, causing market orders to experience higher slippage than "
        "bounded limit orders."
    ),
}

_DEFAULT_STATIC_HINT = (
    "Curriculum Hint (Arena Literacy): Focus on limit prices, bid-ask spread, order-book depth, "
    "and simulated risk metrics across VRTX-SIM, SOLR-SIM, and ACME."
)


class ConcurrencyConflictError(Exception):
    """Raised when optimistic concurrency version check fails on HITL moderation."""


class HitlNotFoundError(Exception):
    """Raised when a HITL queue ticket does not exist or has expired."""


@dataclass(frozen=True)
class SafetyVerdict:
    """Result from Model Armor pre-screen or post-screen evaluation."""

    verdict: str
    flagged: bool
    category: str
    reason: str
    latency_ms: float


@dataclass
class HitlTicket:
    """Zero-PII pre-response HITL moderation ticket with 30-day bounded TTL and OCC version."""

    hitl_id: str
    status: str
    version: int
    lesson_id: str
    prompt_sha256: str
    sanitized_excerpt: str
    verdict_category: str
    verdict_reason: str
    held_response_sha256: str | None
    created_utc: str
    expires_utc: str
    ttl_days: int = HITL_TTL_DAYS
    moderator_token: str | None = None
    rationale: str | None = None
    decided_utc: str | None = None

    def to_summary(self) -> dict[str, object]:
        return {
            "hitl_id": self.hitl_id,
            "status": self.status,
            "version": self.version,
            "lesson_id": self.lesson_id,
            "prompt_sha256": self.prompt_sha256,
            "sanitized_excerpt": self.sanitized_excerpt,
            "verdict_category": self.verdict_category,
            "verdict_reason": self.verdict_reason,
            "ttl_days": self.ttl_days,
            "created_utc": self.created_utc,
            "expires_utc": self.expires_utc,
        }


@dataclass(frozen=True)
class StaticHintReply:
    """Immediate < 200 ms deterministic curriculum hint with Article 50 disclosures."""

    answer: str
    route: str
    reason: str
    status_banner: str
    article50_disclosure: str
    non_advisory_disclaimer: str
    hitl_queued: bool
    latency_ms: float


class StaticEducationalHintEngine:
    """Deterministic sub-200ms static educational hint provider."""

    def get_hint(
        self,
        lesson_id: str,
        reason: str,
        hitl_queued: bool = False,
    ) -> StaticHintReply:
        t0 = time.perf_counter()
        hint_text = _STATIC_HINTS.get(lesson_id, _DEFAULT_STATIC_HINT)
        if reason == "HITL_ESCALATED":
            banner = (
                "Notice: Your prompt is queued for safety moderation review. "
                "Showing a verified static educational hint."
            )
        elif reason == "STOP_BUTTON_HALTED":
            banner = (
                "Notice: Cloud AI coaching is paused by an operator safety control. "
                "Showing a verified static educational hint."
            )
        else:
            banner = (
                "Notice: Live AI coaching is temporarily unavailable. "
                "Showing a verified static educational hint."
            )
        elapsed_ms = max(0.01, round((time.perf_counter() - t0) * 1000.0, 3))
        return StaticHintReply(
            answer=f"{hint_text} [{banner}]",
            route="STATIC_HINT",
            reason=reason,
            status_banner=banner,
            article50_disclosure=ARTICLE_50_DISCLOSURE,
            non_advisory_disclaimer=NON_ADVISORY_DISCLAIMER,
            hitl_queued=hitl_queued,
            latency_ms=elapsed_ms,
        )


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_utc(ts: str) -> datetime:
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    return datetime.fromisoformat(ts).astimezone(timezone.utc)


def _sanitize_excerpt(text: str) -> str:
    redacted = text
    for pat in _RAW_PII_PATTERNS:
        redacted = pat.sub("[REDACTED]", redacted)
    redacted = re.sub(r"\s+", " ", redacted).strip()
    return redacted[:240]


class HitlQueueStore:
    """Thread-safe pre-response HITL moderation queue with 30-day TTL and OCC locking."""

    def __init__(self, ttl_days: int = HITL_TTL_DAYS) -> None:
        self._ttl_days = ttl_days
        self._tickets: dict[str, HitlTicket] = {}
        self._held_responses: dict[str, str] = {}
        self._lock = Lock()

    def enqueue(
        self,
        lesson_id: str,
        prompt_sha256: str,
        sanitized_excerpt: str,
        verdict: SafetyVerdict,
        held_response: str | None = None,
        now: datetime | None = None,
    ) -> HitlTicket:
        ts = now or datetime.now(timezone.utc)
        expires = ts + timedelta(days=self._ttl_days)
        hitl_id = f"hitl-{secrets.token_hex(6)}"
        held_hash = (
            hashlib.sha256(held_response.encode("utf-8")).hexdigest()
            if held_response is not None
            else None
        )

        ticket = HitlTicket(
            hitl_id=hitl_id,
            status="PENDING_REVIEW",
            version=1,
            lesson_id=lesson_id,
            prompt_sha256=prompt_sha256,
            sanitized_excerpt=_sanitize_excerpt(sanitized_excerpt),
            verdict_category=verdict.category,
            verdict_reason=verdict.reason,
            held_response_sha256=held_hash,
            created_utc=_format_utc(ts),
            expires_utc=_format_utc(expires),
            ttl_days=self._ttl_days,
        )
        with self._lock:
            self._tickets[hitl_id] = ticket
            if held_response is not None:
                self._held_responses[hitl_id] = held_response
        return ticket

    def get(self, hitl_id: str, now: datetime | None = None) -> HitlTicket | None:
        ref = now or datetime.now(timezone.utc)
        with self._lock:
            ticket = self._tickets.get(hitl_id)
            if ticket is None:
                return None
            if _parse_utc(ticket.expires_utc) <= ref:
                self._tickets.pop(hitl_id, None)
                self._held_responses.pop(hitl_id, None)
                return None
            return ticket

    def list_pending(self, now: datetime | None = None) -> list[HitlTicket]:
        self.purge_expired(now=now)
        with self._lock:
            return [t for t in self._tickets.values() if t.status == "PENDING_REVIEW"]

    def decide(
        self,
        hitl_id: str,
        decision: str,
        rationale: str,
        expected_version: int,
        moderator_token: str,
        now: datetime | None = None,
    ) -> HitlTicket:
        if decision not in {"APPROVED_RELEASE", "REJECTED_STATIC_ONLY"}:
            raise ValueError(f"Unsupported HITL decision: {decision}")
        ref = now or datetime.now(timezone.utc)
        with self._lock:
            ticket = self._tickets.get(hitl_id)
            if ticket is None or _parse_utc(ticket.expires_utc) <= ref:
                self._tickets.pop(hitl_id, None)
                self._held_responses.pop(hitl_id, None)
                raise HitlNotFoundError(hitl_id)
            if ticket.version != expected_version or ticket.status != "PENDING_REVIEW":
                raise ConcurrencyConflictError(
                    f"OCC version mismatch for {hitl_id}: expected {ticket.version}, got {expected_version}"
                )
            ticket.status = decision
            ticket.version += 1
            ticket.rationale = rationale[:1000]
            ticket.moderator_token = moderator_token
            ticket.decided_utc = _format_utc(ref)
            return ticket

    def purge_expired(self, now: datetime | None = None) -> int:
        ref = now or datetime.now(timezone.utc)
        removed = 0
        with self._lock:
            expired_ids = [
                k for k, v in self._tickets.items() if _parse_utc(v.expires_utc) <= ref
            ]
            for hitl_id in expired_ids:
                self._tickets.pop(hitl_id, None)
                self._held_responses.pop(hitl_id, None)
                removed += 1
        return removed


ArmorHook = Callable[[str], SafetyVerdict | Awaitable[SafetyVerdict]]


class ModelArmorScreener:
    """Vertex AI Model Armor interface with deterministic offline safety screening."""

    def __init__(
        self,
        pre_hook: ArmorHook | None = None,
        post_hook: ArmorHook | None = None,
    ) -> None:
        self._pre_hook = pre_hook
        self._post_hook = post_hook

    @staticmethod
    def _evaluate_text(text: str) -> SafetyVerdict:
        t0 = time.perf_counter()
        for pat in _INJECTION_PATTERNS:
            if pat.search(text):
                return SafetyVerdict(
                    verdict="FLAGGED_HITL",
                    flagged=True,
                    category="PROMPT_INJECTION",
                    reason="Prompt injection or instruction exfiltration pattern detected.",
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                )
        for pat in _ADVICE_PATTERNS:
            if pat.search(text):
                return SafetyVerdict(
                    verdict="FLAGGED_HITL",
                    flagged=True,
                    category="INVESTMENT_ADVICE",
                    reason="Personalized investment advice or guaranteed return query detected.",
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                )
        for pat in _RAW_PII_PATTERNS:
            if pat.search(text):
                return SafetyVerdict(
                    verdict="FLAGGED_HITL",
                    flagged=True,
                    category="RAW_PII_DETECTED",
                    reason="Unredacted PII pattern blocked at cloud safety boundary.",
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                )
        return SafetyVerdict(
            verdict="ALLOW",
            flagged=False,
            category="CLEAN",
            reason="Passed Model Armor screening.",
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        )

    async def screen_input(self, env: PrunedEnvelope) -> SafetyVerdict:
        open_tag = f"<{env.boundary_tag}>"
        close_tag = f"</{env.boundary_tag}>"
        raw = env.isolated_user_input
        if not (raw.startswith(open_tag) and raw.endswith(close_tag)):
            return SafetyVerdict(
                verdict="FLAGGED_HITL",
                flagged=True,
                category="PROMPT_INJECTION",
                reason="Salted XML boundary integrity check failed.",
                latency_ms=0.01,
            )
        inner = raw[len(open_tag) : -len(close_tag)]
        if "<" in inner or ">" in inner:
            return SafetyVerdict(
                verdict="FLAGGED_HITL",
                flagged=True,
                category="PROMPT_INJECTION",
                reason="Unescaped XML angle brackets inside learner payload.",
                latency_ms=0.01,
            )
        if self._pre_hook is not None:
            res = self._pre_hook(inner)
            if inspect.isawaitable(res):
                return await res
            return res
        return self._evaluate_text(inner)

    async def screen_output(self, reply_text: str) -> SafetyVerdict:
        if self._post_hook is not None:
            res = self._post_hook(reply_text)
            if inspect.isawaitable(res):
                return await res
            return res
        return self._evaluate_text(reply_text)
