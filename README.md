# Hybrid GCP & On-Premises Virtual Trading Literacy Arena

[![CI](https://github.com/sonnyprabowo/hybrid-gcp-onprem-virtual-trading-literacy-arena/actions/workflows/ci-validate-lint.yml/badge.svg)](https://github.com/sonnyprabowo/hybrid-gcp-onprem-virtual-trading-literacy-arena/actions/workflows/ci-validate-lint.yml) [![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

Reference architecture and offline verification suite for a dual-region GCP and sovereign on-premises virtual trading literacy arena (`VRTX-SIM`, `SOLR-SIM`, `ACME`), combining deterministic paper-order matching, sub-second cohort leaderboards, private-only replay and curriculum stores over GCP Private Service Connect (PSC), and an Article 50 AI literacy tutor with sovereign PII tokenization and `< 15 s` on-premises `vLLM` failover across On-Premises (`10.144.0.0/16`, `ASN 65200`) and Google Cloud (`us-central1` `10.74.0.0/16` & `us-east4` `10.75.0.0/16`, `ASN 65210`).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/architecture-light.svg">
  <img alt="Hybrid GCP and On-Premises Virtual Trading Literacy Arena Architecture" src="docs/assets/architecture-light.svg" width="100%">
</picture>

## Architecture Overview

- **Learner Edge & Dual-Region Arena**: Next.js `WCAG 2.2 AA` Web Arena UI (`arena.example.com`, `academy.example.com`) sits behind Global External App LB (`3 x 5s` `/api/v1/readyz` probes for `< 45 s` RTO), Cloud CDN, and Cloud Armor WAF, routing to Dual-Region GKE Autopilot (`paper-matching-engine` in Rust, `tournament-leaderboard` in Go) backed by AlloyDB HA + Cross-Region Read Pool, Memorystore Redis, MongoDB Atlas PSC (`10.74/75.240.10`), and Confluent Cloud PSC (`10.74/75.240.20`).
- **AI Literacy Tutor & Safety Controls**: Cloud Run `ai-literacy-tutor` (Direct VPC Egress `.48.0/24`, `--vpc-egress=private-ranges-only`) isolates prompts in salted XML, enforces Vertex AI Model Armor + pre-response HITL escalation (`< 200 ms` static hints), fails over in `< 15 s` (`RPO = 0`) to sovereign on-premises `vLLM` (`10.144.20.20`), and obeys a `<= 50 ms` operator stop-button logged to `36-month` GCS WORM + BigQuery.
- **Hybrid Transit & Sovereign Perimeter**: GCP Network Connectivity Center (`ncc-arena-hub`) and `2`-tunnel active-active HA VPN (`BFD 300ms x 3`, plus 4-tunnel toggle) bridge dual FRR routers (`0.0.0.0/0` denied), a unidirectional market-feed diode (`10.144.10.0/24`, reverse `DROP`), and the Local PII Tokenization Proxy (`10.144.20.0/24`, zero raw PII egress).

## Verification Scope

| Scope | Coverage | Reference |
|---|---|---|
| **Offline Verification Suite** | Python `pytest` suites (`contracts`, `paper-matching`, `leaderboard`, `ai-tutor`, `stop-button`, `pii-proxy`, `onprem-diode`, `k8s`, `lifecycle`, `terraform`, `docs/tco`), Go `vet`/`test`, Rust `cargo test`, `terraform fmt`/`validate`, and `kubectl kustomize` | [Offline Verification](docs/proof/offline-verification.md) · [Repo Hygiene](docs/proof/repo-hygiene-check.md) |
| **Hardening & Accessibility** | Binary/JS/exposure boundary checks, `WCAG 2.2 AA` contrast & layout parity, and manual keyboard/screen-reader walkthrough | [Hardening Audit](docs/proof/rea-hardening-audit.md) · [A11y & Parity](docs/proof/a11y-and-replica-parity.md) · [Manual Walkthrough](docs/proof/manual-a11y-walkthrough.md) |
| **Timed Cloud Sandbox Drill** | Optional manual `workflow_dispatch` via keyless GitHub Actions OIDC WIF (`.github/workflows/cd-oidc-wif-deploy.yml`) capped at `<= $50.00/mo` with scoped teardown | [Live Cloud Drill](docs/proof/live-cloud-drill.md) |

## Quickstart

Requires Python 3.10+, GNU `make` (Git Bash or WSL on Windows), and optional Go 1.23+, Rust `cargo`, `terraform`, `kubectl`, `tflint`, `checkov`, or Docker.

```bash
make test                                                              # run pytest + Go + Rust offline suites
make verify                                                            # run scripts/verify_local.sh + run_test_suite.py
./scripts/deploy.sh --verb preview --plane all --env offline --json    # offline deployment preview (Bash)
./scripts/teardown.sh --verb destroy --env offline --json              # offline teardown preview/check
```

Windows PowerShell 5.1:

```powershell
.\scripts\verify_local.ps1 --verb create --env offline --json; if ($?) { .\scripts\deploy.ps1 --verb preview --plane all --env offline --json }
```

## Cost & FinOps Guardrails

- **Offline CI & Local Runs**: `$0.00/mo` on GitHub Actions `ubuntu-latest` and local workstations.
- **Timed Sandbox Cap**: `<= $50.00/mo` hard budget (`$10 / $25 / $50` alerts at `20% / 50% / 100%` in `infra/gcp/storage_bigquery_finops.tf`), gated by `ENABLE_WIF_DEPLOY=true` and `--confirm-live`, with label-scoped teardown (`env=sandbox`, `app=virtual-trading-literacy-arena`).
- **Steady-State Production TCO**: `$3,620 / mo` total (including `~600 GB/mo` hybrid WAN egress at `$55/mo` and `<= $380/mo` AI coach budget via `>= 60%` prefix caching). See [docs/tco-cost-model.csv](docs/tco-cost-model.csv).

| Plane | Primary Services & Scope | Steady-State Prod (USD/mo) |
|---|---|---:|
| **GCP Compute & AI Edge** | Dual GKE Autopilot, Memorystore Redis, Global App LB + Cloud Armor WAF, Cloud Run + Vertex AI (`<= $380/mo`) | `$1,695` |
| **GCP Data, Hybrid & Gov** | AlloyDB HA + CRR, NCC + HA VPN (`~600 GB/mo` WAN egress at `$55/mo`), 4 PSC VIPs, Split-Horizon DNS, 36-mo WORM + BQ + KMS | `$1,105` |
| **Ecosystem Managed Data** | MongoDB Atlas Private PSC (`30d` HITL TTL), Confluent Cloud Private PSC (Cluster Linking), OSS Grafana LGTM (`30d`) | `$820` |
| **Sovereign On-Premises** | Dual FRR (`10.144.0.0/16`), One-Way Diode (`VRTX-SIM`), Local PII Tokenization Proxy, Sovereign `vLLM` GPU (`<= 5%`) | `$0` |
| **Total Steady-State TCO** | **Dual-region GCP + Private PSC + Sovereign On-Premises** | **`$3,620 / mo`** |

## Repository Layout

```text
hybrid-gcp-onprem-virtual-trading-literacy-arena/
├── .github/workflows/   # SHA-pinned CI (ci-validate-lint.yml) and WIF-gated CD (cd-oidc-wif-deploy.yml)
├── app/                 # paper-matching-engine (Rust), tournament-leaderboard (Go), ai-literacy-tutor & ai-stop-audit (Python), pii-tokenization-proxy, web-arena-ui
├── contracts/           # OpenAPI 3.1 REST, WebSocket/SSE stream, Confluent replay/outbox, and 36-mo WORM schemas
├── docs/                # Dark/Light SVGs (assets/), ADRs (001..003), Runbooks (RB-01..03), proof/, tco-cost-model.csv
├── infra/               # Terraform stacks: gcp/ (multi-OS .terraform.lock.hcl), ecosystem/, onprem/
├── k8s/                 # Base Kustomize Zonal workloads, NetworkPolicies, and regional overlays (gcp-primary-arena, gcp-dr-arena)
├── local-companion/     # Local $0.00 unidirectional market-feed diode simulator (diode-sim)
├── scripts/             # Cross-OS CLI twins (.sh + .ps1) and unified test runner (run_test_suite.py)
├── tests/               # Offline Pytest verification suites (contracts, services, k8s, lifecycle, terraform, docs/tco)
├── tools/sim/           # Deterministic arena load, AI failover (< 15s), and stop-button (<= 50ms) simulator
├── Makefile             # fmt, lint, test, verify, plan, deploy, teardown targets
└── LICENSE              # Apache License 2.0
```

## Documentation

- **Verification & Proofs**: [Offline Verification](docs/proof/offline-verification.md) · [Hardening Audit](docs/proof/rea-hardening-audit.md) · [A11y & Parity](docs/proof/a11y-and-replica-parity.md) · [Repo Hygiene](docs/proof/repo-hygiene-check.md) · [Manual A11y Walkthrough](docs/proof/manual-a11y-walkthrough.md) · [Live Cloud Drill](docs/proof/live-cloud-drill.md)
- **Architecture Decisions**: [ADR-001: One-Way Diode & Hybrid NCC HA VPN](docs/adr/ADR-001-one-way-diode-and-hybrid-ncc-havpn.md) · [ADR-002: Sovereign PII Proxy & AI Tutor Failover](docs/adr/ADR-002-sovereign-pii-proxy-and-ai-tutor-failover.md) · [ADR-003: Polyglot Services & Private PSC Stores](docs/adr/ADR-003-polyglot-services-and-private-psc-stores.md)
- **Operations & FinOps**: [RB-01: AI Circuit Breaker & Stop-Button](docs/runbooks/RB-01-ai-circuit-breaker-and-stop-button.md) · [RB-02: Regional Failover & DR Promotion](docs/runbooks/RB-02-regional-failover-and-dr-promotion.md) · [RB-03: Sandbox FinOps & Scoped Teardown](docs/runbooks/RB-03-sandbox-finops-and-scoped-teardown.md) · [TCO Cost Model (CSV)](docs/tco-cost-model.csv) · [LICENSE](LICENSE)
