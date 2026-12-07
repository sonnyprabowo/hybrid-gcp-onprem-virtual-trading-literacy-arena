# ADR-002: Sovereign PII Tokenization Proxy and AI Tutor Failover

- **Status**: Accepted
- **Scope**: `app/pii-tokenization-proxy/`, `app/ai-literacy-tutor/`, `app/ai-stop-audit/`, `infra/gcp/cloudrun_ai.tf`, `infra/gcp/storage_bigquery_finops.tf`

## Context

Institutional cohort learners carry sensitive identity attributes that must never leave the on-premises perimeter (`10.144.20.0/24`), while all learners expect Article 50 AI literacy coaching with prompt-injection defenses, pre-response moderation, `< 15 s` resilience against cloud LLM outages, `<= 50 ms` operator emergency halt capability, and `36-month` immutable compliance records.

## Decision

1. **Sovereign Local PII Tokenization Proxy (`10.144.20.10`)**: Intercepts institutional prompts on-premises, replaces names/student IDs/accounts with opaque tokens (`TOKENIZED_REDACTED_CONTEXT_ONLY`), blocks raw PII egress, and performs detokenization strictly on the inbound response path.
2. **Cloud Run `ai-literacy-tutor` & `TutorModelAdapter`**: Deployed in `us-central1` and `us-east4` with Direct VPC Egress (`.48.0/24`, `PRIVATE_RANGES_ONLY`), wrapping untrusted inputs in salted XML envelopes, pruning inputs to `<= 1,500` tokens (`<= 400` output, `<= 512` reasoning), and enforcing `>= 60%` prefix caching (`Cost_step <= $0.0018`, `<= $380/mo`).
3. **Vertex AI Model Armor & Pre-Response HITL**: Screens prompts and responses (`>= 95%` routine turns on Vertex AI). Flagged or advisory-risk outputs are held in a `30d` TTL MongoDB Atlas HITL queue while returning `< 200 ms` deterministic static educational hints.
4. **Bounded `< 15 s` Circuit Breaker & `<= 50 ms` Stop-Button**: Uses a single `5 s` TTFT timeout (inclusive of `3 s` connect) per attempt; `2` consecutive failures open the breaker for `30 s` and route in `<= 3.5 s` (`<= 13.5 s < 15 s` total RTO, `RPO = 0`) over NCC/HA VPN to sovereign on-premises `vLLM` (`10.144.20.20:8000/v1`, `<= 5%` traffic). An atomic Redis kill-switch (`redis-stop-usc1`) halts cloud AI dispatch in `<= 50 ms` without disrupting paper trading, writing zero-PII records to `36-month` GCS Bucket Lock WORM and `30d` BigQuery telemetry.

```mermaid
flowchart TD
    subgraph onprem_pii ["Sovereign On-Premises (10.144.20.0/24)"]
        COHORT["Institutional Cohort Prompt (Raw PII)"]
        PROXY["Local PII Tokenization Proxy (.10 - 0 Raw PII Egress)"]
        VLLM["Sovereign vLLM Fallback (.20:8000/v1 - <= 5% Traffic)"]
        COHORT -->|"Tokenize Outbound"| PROXY
        PROXY -->|"Inbound Detokenization Only"| COHORT
    end

    subgraph gcp_tutor ["Cloud Run ai-literacy-tutor (Direct VPC .48.0/24 PRIVATE_RANGES_ONLY)"]
        ADAPT["TutorModelAdapter (Salted XML + <= 1,500 Token Pruner)"]
        STOP["Stop-Button Check (redis-stop-usc1 <= 50ms)"]
        ARMOR["Vertex AI Model Armor + Managed LLM (>= 95% Turns)"]
        HITL["Atlas HITL Queue (30d TTL) + < 200ms Static Hint"]
        WORM["36-Month GCS Bucket Lock WORM + BigQuery Zero-PII"]
        ADAPT --> STOP
        STOP -->|"ACTIVE"| ARMOR
        STOP -->|"HALTED <= 50ms"| HITL
        ARMOR -->|"Flagged Output"| HITL
        ARMOR -->|"2 x 5s TTFT Fault (< 15s RTO)"| VLLM
        ARMOR --> WORM
        HITL --> WORM
        VLLM --> WORM
    end

    PROXY -->|"Tokenized Context via HA VPN"| ADAPT
    ARMOR -->|"Tokenized Safe Reply"| PROXY
```

## Consequences

- **Zero Raw PII Leakage**: Cloud inference, HITL moderation queues, Grafana LGTM, and 36-month WORM storage observe only opaque session tokens and SHA-256 prompt hashes.
- **Deterministic Failover Math**: Combining TCP connect inside the `5 s` TTFT cap guarantees two attempts plus VPN cutover finish inside `13.5 s < 15 s`.
- **Continuous Safe Coaching**: Dual-LLM failure or emergency halt immediately degrades to `< 200 ms` static educational hints with Article 50 banners.

## Alternatives Considered

- **Cloud-Side PII Redaction**: Rejected because raw student attributes would cross the hybrid WAN boundary before redaction.
- **Separate `3 s` Connect + `5 s` Read Timeouts**: Rejected because two failures (`16 s`) would exceed the `< 15 s` failover budget.
