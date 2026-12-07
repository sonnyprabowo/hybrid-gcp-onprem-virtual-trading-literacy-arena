# ADR-003: Polyglot Arena Services and Private GCP PSC Data Stores

- **Status**: Accepted
- **Scope**: `app/paper-matching-engine/`, `app/tournament-leaderboard/`, `app/web-arena-ui/`, `infra/gcp/alloydb_redis.tf`, `infra/gcp/gke_edge.tf`, `infra/ecosystem/`

## Context

Supporting `~100K` concurrent tournament learners requires sub-200 ms p95 order fills and leaderboard commits, zero cross-region health poisoning, `< 45 s` regional failover RTO, `WCAG 2.2 AA` accessibility, and zero public database/broker IP allowlists.

## Decision

1. **Polyglot Service Specialization**:
   - `paper-matching-engine` (Rust): Deterministic virtual order matching (`VRTX-SIM`, `SOLR-SIM`, `ACME`), `Idempotency-Key` deduplication (`409` on mismatch), and `<= 64 KB` payload bounds.
   - `tournament-leaderboard` (Go `1.23+`): High-throughput Memorystore Redis sorted-set rankings reconciled asynchronously from Confluent outbox events, with regional stale-marked fallback.
   - `web-arena-ui` (Next.js/React TypeScript): `WCAG 2.2 AA` UI (`en-US` + ICU bundles, `aria-live` status banners) served behind `be-arena-edge` Global External App LB (`3 x 5s` `/api/v1/readyz` probes), Cloud CDN, and Cloud Armor anti-bot WAF.
2. **Isolated Regional GKE Autopilot & Per-Region Readiness**: Deploy `gke-arena-usc1` and `gke-arena-use4` with container-native Zonal endpoints (`k8s/base/services-zonal-neg.yaml`) and strict per-region `/api/v1/readyz` isolation so transient PSC faults never poison the healthy peer region.
3. **Private Single-Cloud Polyglot Data Stores**:
   - **AlloyDB HA + Cross-Region Read Pool** (`10.74/75.64.0/24`): ACID virtual cash/positions with optimistic concurrency (`version` -> `409`), `< 5 s` RPO, and KMS CMEK.
   - **Memorystore Redis Cluster**: Dual-region PSC-connected Redis (`IAM Auth` + `TLS`) for sub-second rankings and degraded read fallback.
   - **MongoDB Atlas & Confluent Cloud via GCP PSC** (`10.74/75.240.10` and `.20`): Dedicated `allow_psc_global_access = true` forwarding rules with `public_ip_allowlists = []`, hosting curriculum/HITL stores (`30d` TTL) and Cluster Linking crash-replay streams (`0` lost offsets).
   - **OSS Grafana LGTM (`infra/ecosystem/grafana_lgtm.tf`)**: Private in-cluster telemetry with zero-PII scrubbing and `30d` (`720h`) hard TTL.

```mermaid
flowchart TD
    subgraph edge_plane ["Global Ingress (Cloud Armor WAF + Cloud CDN + 3x5s Probes)"]
        LB["be-arena-edge (EXTERNAL_MANAGED Anycast)"]
    end

    subgraph gke_plane ["Dual-Region GKE Autopilot (Zonal Endpoints, Isolated /readyz)"]
        GKE1["gke-arena-usc1 (us-central1): Rust Matching + Go Leaderboard + Next.js UI"]
        GKE2["gke-arena-use4 (us-east4): Standby Matching + Leaderboard + Next.js UI"]
        LGTM["OSS Grafana LGTM (30d Hard TTL, Zero-PII Scrubbing)"]
        GKE1 --> LGTM
        GKE2 --> LGTM
    end

    subgraph data_plane ["Private Data & Managed SaaS PSC Plane (0 Public Allowlists)"]
        ALLOY["AlloyDB HA + CRR Read Pool (10.74/75.64.0/24, < 5s RPO)"]
        REDIS["Memorystore Redis Clusters (IAM Auth + TLS, Stale Fallback)"]
        ATLAS[("MongoDB Atlas PSC 10.74/75.240.10 (Courses, Quizzes, HITL)")]
        CONFLUENT[("Confluent Kafka PSC 10.74/75.240.20 (Cluster Linking Replay)")]
    end

    LB -->|"Zonal Endpoint Primary"| GKE1
    LB -->|"Zonal Endpoint DR (< 45s RTO)"| GKE2
    GKE1 -->|"ACID OCC Ledger"| ALLOY
    GKE2 -->|"CRR Read Pool / Promote"| ALLOY
    GKE1 -->|"Sub-200ms Ranks"| REDIS
    GKE2 -->|"Regional Stale Fallback"| REDIS
    GKE1 -->|"Private PSC (27017)"| ATLAS
    GKE2 -->|"DR Private PSC (27017)"| ATLAS
    GKE1 -->|"Private PSC (9092)"| CONFLUENT
    GKE2 -->|"Cluster Linking Offsets"| CONFLUENT
```

## Consequences

- **Predictable Tail Latency & Resilience**: Rust matching eliminates GC pauses, while per-region `/readyz` isolation and `3 x 5s` probes cap worst-case regional failover at `<= 35 s < 45 s`.
- **Zero Public SaaS Exposure**: Both MongoDB Atlas and Confluent Cloud reject `0.0.0.0/0` allowlists and accept traffic strictly over private GCP PSC VIPs.

## Alternatives Considered

- **Single Shared Relational Store for Ranks, Replay & Curriculum**: Rejected due to lock contention between sorted-set leaderboard bursts, replay streams, and ACID virtual cash updates.
- **Public IP Allowlists for SaaS Data Stores**: Rejected to eliminate NAT egress management and prevent internet-facing data plane exposure.
