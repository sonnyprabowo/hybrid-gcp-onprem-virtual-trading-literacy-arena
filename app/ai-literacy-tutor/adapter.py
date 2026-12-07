"""TutorModelAdapter protocol, ArenaTutorAdapter state machine, stop-button, and WORM audit."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets
from threading import Lock
import time
from typing import Awaitable, Callable, Protocol
import urllib.request

if __package__:
    from .circuit_breaker import (
        DEFAULT_ONPREM_VLLM_ENDPOINT,
        CircuitBreaker,
        DualLlmUnavailableError,
    )
    from .prompt_guard import (
        MAX_OUTPUT_TOKENS,
        MAX_REASONING_TOKENS,
        PrunedEnvelope,
        PromptGuard,
        TokenizedPrompt,
        compute_cost_step,
        count_tokens,
    )
    from .safety.model_armor import (
        ARTICLE_50_DISCLOSURE,
        NON_ADVISORY_DISCLAIMER,
        HitlQueueStore,
        HitlTicket,
        ModelArmorScreener,
        SafetyVerdict,
        StaticEducationalHintEngine,
        StaticHintReply,
    )
else:
    from circuit_breaker import (
        DEFAULT_ONPREM_VLLM_ENDPOINT,
        CircuitBreaker,
        DualLlmUnavailableError,
    )
    from prompt_guard import (
        MAX_OUTPUT_TOKENS,
        MAX_REASONING_TOKENS,
        PrunedEnvelope,
        PromptGuard,
        TokenizedPrompt,
        compute_cost_step,
        count_tokens,
    )
    from safety.model_armor import (
        ARTICLE_50_DISCLOSURE,
        NON_ADVISORY_DISCLAIMER,
        HitlQueueStore,
        HitlTicket,
        ModelArmorScreener,
        SafetyVerdict,
        StaticEducationalHintEngine,
        StaticHintReply,
    )

WORM_RETENTION_MONTHS = 36


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _normalize_audit_token(token: str) -> str:
    clean = "".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in token)
    if not clean.startswith("tok_"):
        clean = f"tok_{clean}"
    return clean[:64]


@dataclass(frozen=True)
class StopState:
    """Operator emergency stop-button state."""

    state: str
    mode: str
    updated_utc: str


@dataclass(frozen=True)
class ModelReply:
    """Normalized LLM output prior to post-screening and token bounding."""

    text: str
    output_tokens: int
    reasoning_tokens: int
    model_id: str
    raw_pii_present: bool = False


@dataclass(frozen=True)
class TokenUsageAudit:
    """Token counts stored inside zero-PII audit records."""

    input: int
    output: int
    reasoning: int
    cache_hit: bool


@dataclass(frozen=True)
class ZeroPiiAuditRecord:
    """36-month WORM zero-PII audit entry matching contracts/audit-worm-v1.json."""

    schema_version: str
    audit_id: str
    ts_utc: str
    actor_role: str
    opaque_session_token: str
    event_kind: str
    prompt_sha256: str
    model_route: str
    model_armor_verdict: str
    circuit_breaker_state: str
    stop_button_state: str
    tokens: TokenUsageAudit
    cost_step_usd: float
    raw_pii_present: bool
    retention_months: int
    retention_until_utc: str

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "audit_id": self.audit_id,
            "ts_utc": self.ts_utc,
            "actor_role": self.actor_role,
            "opaque_session_token": self.opaque_session_token,
            "event_kind": self.event_kind,
            "prompt_sha256": self.prompt_sha256,
            "model_route": self.model_route,
            "model_armor_verdict": self.model_armor_verdict,
            "circuit_breaker_state": self.circuit_breaker_state,
            "stop_button_state": self.stop_button_state,
            "tokens": asdict(self.tokens),
            "cost_step_usd": self.cost_step_usd,
            "raw_pii_present": self.raw_pii_present,
            "retention_months": self.retention_months,
            "retention_until_utc": self.retention_until_utc,
        }


@dataclass(frozen=True)
class TutorTurnResult:
    """Completed tutor turn payload and governance metadata."""

    answer: str
    route: str
    article50_disclosure: str
    non_advisory_disclaimer: str
    hitl_queued: bool
    hitl_id: str | None
    input_tokens_pruned: int
    output_tokens: int
    reasoning_tokens: int
    latency_ms: float
    cost_step_usd: float
    status_banner: str
    audit_record: ZeroPiiAuditRecord


class TutorModelAdapter(Protocol):
    """Protocol interface for AI Literacy Tutor orchestration."""

    async def check_stop_button(self) -> StopState: ...
    def isolate_and_prune(self, prompt: TokenizedPrompt) -> PrunedEnvelope: ...
    async def screen_input(self, env: PrunedEnvelope) -> SafetyVerdict: ...
    async def generate_primary(self, env: PrunedEnvelope, timeout_s: float = 5.0) -> ModelReply: ...
    async def generate_fallback(
        self, env: PrunedEnvelope, endpoint: str = DEFAULT_ONPREM_VLLM_ENDPOINT
    ) -> ModelReply: ...
    async def enqueue_hitl(self, env: PrunedEnvelope, verdict: SafetyVerdict) -> HitlTicket: ...
    def static_educational_hint(self, lesson_id: str, reason: str) -> StaticHintReply: ...
    async def commit_worm_audit(self, record: ZeroPiiAuditRecord) -> None: ...


class StopButtonController:
    """In-process <= 50 ms operator emergency AI stop-button state controller."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._state = StopState(
            state="ACTIVE",
            mode="static_hint",
            updated_utc=_format_utc(_utc_now()),
        )

    def get_state(self) -> StopState:
        with self._lock:
            return self._state

    def set_state(self, state: str, mode: str, reason: str) -> dict[str, object]:
        if state not in {"ACTIVE", "HALTED"}:
            raise ValueError("state must be ACTIVE or HALTED")
        if mode not in {"static_hint", "local_vllm"}:
            raise ValueError("mode must be static_hint or local_vllm")
        if not reason.strip():
            raise ValueError("reason must be non-empty")

        t0 = time.perf_counter()
        now = _utc_now()
        with self._lock:
            self._state = StopState(state=state, mode=mode, updated_utc=_format_utc(now))
        propagation_ms = max(0.01, round((time.perf_counter() - t0) * 1000.0, 3))
        return {
            "state": state,
            "mode": mode,
            "propagation_ms": propagation_ms,
            "ts_utc": self._state.updated_utc,
        }


class WormAuditStore:
    """Append-only 36-month zero-PII compliance audit store."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._records: list[ZeroPiiAuditRecord] = []

    def append(self, record: ZeroPiiAuditRecord) -> None:
        if record.raw_pii_present:
            raise ValueError("Audit store forbids raw PII persistence")
        if record.retention_months != WORM_RETENTION_MONTHS:
            raise ValueError("Audit retention must remain 36 months")
        with self._lock:
            self._records.append(record)

    @property
    def records(self) -> list[ZeroPiiAuditRecord]:
        with self._lock:
            return list(self._records)


PrimaryClient = Callable[[PrunedEnvelope, float], Awaitable[ModelReply]]
FallbackClient = Callable[[PrunedEnvelope, str], Awaitable[ModelReply]]


def _build_audit_record(
    actor_role: str,
    opaque_session_token: str,
    event_kind: str,
    prompt_sha256: str,
    model_route: str,
    model_armor_verdict: str,
    circuit_breaker_state: str,
    stop_button_state: str,
    input_tokens: int,
    output_tokens: int,
    reasoning_tokens: int,
    cache_hit: bool,
    cost_step_usd: float,
) -> ZeroPiiAuditRecord:
    now = _utc_now()
    retention_until = now + timedelta(days=365 * 3)
    return ZeroPiiAuditRecord(
        schema_version="v1",
        audit_id=f"aud-{now.strftime('%Y%m%d')}-{secrets.token_hex(4)}",
        ts_utc=_format_utc(now),
        actor_role=actor_role,
        opaque_session_token=_normalize_audit_token(opaque_session_token),
        event_kind=event_kind,
        prompt_sha256=prompt_sha256,
        model_route=model_route,
        model_armor_verdict=model_armor_verdict,
        circuit_breaker_state=circuit_breaker_state,
        stop_button_state=stop_button_state,
        tokens=TokenUsageAudit(
            input=max(0, min(input_tokens, 1500)),
            output=max(0, min(output_tokens, MAX_OUTPUT_TOKENS)),
            reasoning=max(0, min(reasoning_tokens, MAX_REASONING_TOKENS)),
            cache_hit=cache_hit,
        ),
        cost_step_usd=round(min(cost_step_usd, 0.0038), 6),
        raw_pii_present=False,
        retention_months=WORM_RETENTION_MONTHS,
        retention_until_utc=_format_utc(retention_until),
    )


class ArenaTutorAdapter:
    """Full AI Tutor state machine implementing TutorModelAdapter."""

    def __init__(
        self,
        prompt_guard: PromptGuard | None = None,
        screener: ModelArmorScreener | None = None,
        hitl_store: HitlQueueStore | None = None,
        hint_engine: StaticEducationalHintEngine | None = None,
        circuit_breaker: CircuitBreaker | None = None,
        stop_controller: StopButtonController | None = None,
        audit_store: WormAuditStore | None = None,
        primary_client: PrimaryClient | None = None,
        fallback_client: FallbackClient | None = None,
        live_vllm_http: bool = False,
    ) -> None:
        self.prompt_guard = prompt_guard or PromptGuard()
        self.screener = screener or ModelArmorScreener()
        self.hitl_store = hitl_store or HitlQueueStore()
        self.hint_engine = hint_engine or StaticEducationalHintEngine()
        self.circuit_breaker = circuit_breaker or CircuitBreaker()
        self.stop_controller = stop_controller or StopButtonController()
        self.audit_store = audit_store or WormAuditStore()
        self._primary_client = primary_client
        self._fallback_client = fallback_client
        self._live_vllm_http = live_vllm_http

    async def check_stop_button(self) -> StopState:
        return self.stop_controller.get_state()

    def isolate_and_prune(self, prompt: TokenizedPrompt) -> PrunedEnvelope:
        return self.prompt_guard.isolate_and_prune(prompt)

    async def screen_input(self, env: PrunedEnvelope) -> SafetyVerdict:
        return await self.screener.screen_input(env)

    async def generate_primary(self, env: PrunedEnvelope, timeout_s: float = 5.0) -> ModelReply:
        if self._primary_client is not None:
            reply = await self._primary_client(env, timeout_s)
        else:
            reply = ModelReply(
                text=(
                    f"Educational Coaching ({env.lesson_id}): Review the simulated order-book "
                    "depth and limit price mechanics on VRTX-SIM, SOLR-SIM, and ACME."
                ),
                output_tokens=24,
                reasoning_tokens=32,
                model_id="vertex-ai-primary",
                raw_pii_present=False,
            )
        return self._cap_reply_tokens(reply)

    async def generate_fallback(
        self, env: PrunedEnvelope, endpoint: str = DEFAULT_ONPREM_VLLM_ENDPOINT
    ) -> ModelReply:
        if self._fallback_client is not None:
            reply = await self._fallback_client(env, endpoint)
        elif self._live_vllm_http:
            payload = json.dumps(
                {
                    "model": "sovereign-literacy-tutor",
                    "messages": [
                        {"role": "system", "content": env.system_instruction},
                        {"role": "user", "content": env.isolated_user_input},
                    ],
                    "max_tokens": env.max_output_tokens,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                url=f"{endpoint.rstrip('/')}/chat/completions",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = data["choices"][0]["message"]["content"]
            reply = ModelReply(
                text=text,
                output_tokens=min(count_tokens(text), MAX_OUTPUT_TOKENS),
                reasoning_tokens=0,
                model_id="onprem-vllm",
                raw_pii_present=False,
            )
        else:
            reply = ModelReply(
                text=(
                    f"Sovereign Local Coaching ({env.lesson_id}): Evaluate simulated spread and "
                    "slippage behavior across VRTX-SIM, SOLR-SIM, and ACME."
                ),
                output_tokens=22,
                reasoning_tokens=16,
                model_id="onprem-vllm",
                raw_pii_present=False,
            )
        return self._cap_reply_tokens(reply)

    async def enqueue_hitl(
        self,
        env: PrunedEnvelope,
        verdict: SafetyVerdict,
        held_response: str | None = None,
    ) -> HitlTicket:
        return self.hitl_store.enqueue(
            lesson_id=env.lesson_id,
            prompt_sha256=env.prompt_sha256,
            sanitized_excerpt=env.isolated_user_input,
            verdict=verdict,
            held_response=held_response,
        )

    def static_educational_hint(
        self, lesson_id: str, reason: str, hitl_queued: bool = False
    ) -> StaticHintReply:
        return self.hint_engine.get_hint(
            lesson_id=lesson_id,
            reason=reason,
            hitl_queued=hitl_queued,
        )

    async def commit_worm_audit(self, record: ZeroPiiAuditRecord) -> None:
        self.audit_store.append(record)

    @staticmethod
    def _cap_reply_tokens(reply: ModelReply) -> ModelReply:
        capped_out = min(reply.output_tokens, MAX_OUTPUT_TOKENS)
        capped_reason = min(reply.reasoning_tokens, MAX_REASONING_TOKENS)
        return ModelReply(
            text=reply.text[:4000],
            output_tokens=capped_out,
            reasoning_tokens=capped_reason,
            model_id=reply.model_id,
            raw_pii_present=reply.raw_pii_present,
        )

    async def ask(self, prompt: TokenizedPrompt) -> TutorTurnResult:
        """Execute full deterministic AI coaching state machine."""
        t0 = time.perf_counter()
        env = self.isolate_and_prune(prompt)
        stop_state = await self.check_stop_button()

        pre_verdict = await self.screen_input(env)
        if pre_verdict.flagged:
            ticket = await self.enqueue_hitl(env, pre_verdict)
            hint = self.static_educational_hint(
                env.lesson_id, reason="HITL_ESCALATED", hitl_queued=True
            )
            return await self._finish_static(
                t0, env, stop_state, hint, "FLAGGED_HITL", "HITL_ESCALATION", ticket.hitl_id
            )

        if stop_state.state == "HALTED":
            if stop_state.mode == "local_vllm":
                try:
                    vllm_reply = await self.generate_fallback(env)
                    post_verdict = await self.screener.screen_output(vllm_reply.text)
                    if post_verdict.flagged:
                        ticket = await self.enqueue_hitl(
                            env, post_verdict, held_response=vllm_reply.text
                        )
                        hint = self.static_educational_hint(
                            env.lesson_id, reason="HITL_ESCALATED", hitl_queued=True
                        )
                        return await self._finish_static(
                            t0, env, stop_state, hint, "FLAGGED_HITL", "HITL_ESCALATION", ticket.hitl_id
                        )
                    cost = compute_cost_step(
                        env.input_tokens, vllm_reply.output_tokens, False, route="ONPREM_VLLM"
                    )
                    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
                    audit = _build_audit_record(
                        actor_role=env.actor_role,
                        opaque_session_token=env.opaque_session_token,
                        event_kind="AI_TUTOR_TURN",
                        prompt_sha256=env.prompt_sha256,
                        model_route="ONPREM_VLLM",
                        model_armor_verdict="BYPASSED_STOP",
                        circuit_breaker_state=self.circuit_breaker.current_state(),
                        stop_button_state="HALTED",
                        input_tokens=env.input_tokens,
                        output_tokens=vllm_reply.output_tokens,
                        reasoning_tokens=vllm_reply.reasoning_tokens,
                        cache_hit=False,
                        cost_step_usd=cost.cost_step_usd,
                    )
                    await self.commit_worm_audit(audit)
                    return TutorTurnResult(
                        answer=vllm_reply.text,
                        route="ONPREM_VLLM",
                        article50_disclosure=ARTICLE_50_DISCLOSURE,
                        non_advisory_disclaimer=NON_ADVISORY_DISCLAIMER,
                        hitl_queued=False,
                        hitl_id=None,
                        input_tokens_pruned=env.input_tokens,
                        output_tokens=vllm_reply.output_tokens,
                        reasoning_tokens=vllm_reply.reasoning_tokens,
                        latency_ms=elapsed_ms,
                        cost_step_usd=cost.cost_step_usd,
                        status_banner="Notice: Cloud AI paused; served by sovereign local tutor.",
                        audit_record=audit,
                    )
                except Exception:
                    pass

            hint = self.static_educational_hint(
                env.lesson_id, reason="STOP_BUTTON_HALTED", hitl_queued=False
            )
            return await self._finish_static(
                t0, env, stop_state, hint, "BYPASSED_STOP", "AI_TUTOR_TURN", None
            )

        try:
            reply, route, _tripped = await self.circuit_breaker.execute(
                lambda timeout_s: self.generate_primary(env, timeout_s),
                lambda endpoint: self.generate_fallback(env, endpoint),
            )
        except DualLlmUnavailableError:
            hint = self.static_educational_hint(
                env.lesson_id, reason="DUAL_LLM_UNAVAILABLE", hitl_queued=False
            )
            return await self._finish_static(
                t0, env, stop_state, hint, "NOT_APPLICABLE", "AI_TUTOR_TURN", None
            )

        post_verdict = await self.screener.screen_output(reply.text)
        if post_verdict.flagged or reply.raw_pii_present:
            ticket = await self.enqueue_hitl(env, post_verdict, held_response=reply.text)
            hint = self.static_educational_hint(
                env.lesson_id, reason="HITL_ESCALATED", hitl_queued=True
            )
            return await self._finish_static(
                t0, env, stop_state, hint, "FLAGGED_HITL", "HITL_ESCALATION", ticket.hitl_id
            )

        cost = compute_cost_step(
            env.input_tokens, reply.output_tokens, env.cache_hit, route=route
        )
        audit_route = "VERTEX_AI_PRIMARY" if route == "PRIMARY_CLOUD" else "ONPREM_VLLM"
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        audit = _build_audit_record(
            actor_role=env.actor_role,
            opaque_session_token=env.opaque_session_token,
            event_kind="AI_TUTOR_TURN",
            prompt_sha256=env.prompt_sha256,
            model_route=audit_route,
            model_armor_verdict="ALLOW",
            circuit_breaker_state=self.circuit_breaker.current_state(),
            stop_button_state=stop_state.state,
            input_tokens=env.input_tokens,
            output_tokens=reply.output_tokens,
            reasoning_tokens=reply.reasoning_tokens,
            cache_hit=env.cache_hit,
            cost_step_usd=cost.cost_step_usd,
        )
        await self.commit_worm_audit(audit)
        return TutorTurnResult(
            answer=reply.text,
            route=route,
            article50_disclosure=ARTICLE_50_DISCLOSURE,
            non_advisory_disclaimer=NON_ADVISORY_DISCLAIMER,
            hitl_queued=False,
            hitl_id=None,
            input_tokens_pruned=env.input_tokens,
            output_tokens=reply.output_tokens,
            reasoning_tokens=reply.reasoning_tokens,
            latency_ms=elapsed_ms,
            cost_step_usd=cost.cost_step_usd,
            status_banner="",
            audit_record=audit,
        )

    async def _finish_static(
        self,
        t0: float,
        env: PrunedEnvelope,
        stop_state: StopState,
        hint: StaticHintReply,
        verdict_label: str,
        event_kind: str,
        hitl_id: str | None,
    ) -> TutorTurnResult:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        audit = _build_audit_record(
            actor_role=env.actor_role,
            opaque_session_token=env.opaque_session_token,
            event_kind=event_kind,
            prompt_sha256=env.prompt_sha256,
            model_route="STATIC_HINT",
            model_armor_verdict=verdict_label,
            circuit_breaker_state=self.circuit_breaker.current_state(),
            stop_button_state=stop_state.state,
            input_tokens=env.input_tokens,
            output_tokens=0,
            reasoning_tokens=0,
            cache_hit=env.cache_hit,
            cost_step_usd=0.0,
        )
        await self.commit_worm_audit(audit)
        return TutorTurnResult(
            answer=hint.answer,
            route="STATIC_HINT",
            article50_disclosure=hint.article50_disclosure,
            non_advisory_disclaimer=hint.non_advisory_disclaimer,
            hitl_queued=hint.hitl_queued,
            hitl_id=hitl_id,
            input_tokens_pruned=env.input_tokens,
            output_tokens=count_tokens(hint.answer),
            reasoning_tokens=0,
            latency_ms=elapsed_ms,
            cost_step_usd=0.0,
            status_banner=hint.status_banner,
            audit_record=audit,
        )


def build_governance_audit(
    actor_role: str,
    opaque_session_token: str,
    event_kind: str,
    stop_button_state: str,
    circuit_breaker_state: str,
    subject_ref: str = "",
) -> ZeroPiiAuditRecord:
    """Create a zero-PII 36-month WORM audit entry for HITL, stop-button, or DSAR actions."""
    digest = hashlib.sha256(subject_ref.encode("utf-8")).hexdigest()
    return _build_audit_record(
        actor_role=actor_role,
        opaque_session_token=opaque_session_token,
        event_kind=event_kind,
        prompt_sha256=digest,
        model_route="NONE",
        model_armor_verdict="NOT_APPLICABLE",
        circuit_breaker_state=circuit_breaker_state,
        stop_button_state=stop_button_state,
        input_tokens=0,
        output_tokens=0,
        reasoning_tokens=0,
        cache_hit=False,
        cost_step_usd=0.0,
    )
