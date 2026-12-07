# Timed Live-Cloud Sandbox Drill & Verification Receipt

- **Execution Status**: **Pending Timed Sandbox Execution** (unexecuted in `$0.00/mo` offline CI)
- **Budget Guardrail**: `<= $50.00/mo` hard monthly cap (`$10 / $25 / $50` Pub/Sub + email alerts at `20% / 50% / 100%` configured in `infra/gcp/storage_bigquery_finops.tf`)
- **Authentication Mode**: Keyless GitHub Actions OIDC Workload Identity Federation (`.github/workflows/cd-oidc-wif-deploy.yml`) or gated CLI invocation (`ENABLE_WIF_DEPLOY=true`, `ENABLE_LIVE_INFRA=1`, `--confirm-live`)
- **Teardown Scope**: `labels.env=sandbox AND labels.app=virtual-trading-literacy-arena` (production `--env prod` is blocked by deletion protection)

## Purpose

Offline CI validates HCL syntax, static security policy, Kustomize rendering, compiled binaries, and protocol/circuit-breaker simulators at `$0.00/mo`. Live GCP control-plane provisioning, HA VPN BGP/BFD convergence, immutable `@sha256:` image digest read-back, live Vertex AI Model Armor & private PSC peering, and billed-resource cleanup require a funded sandbox window. This runbook defines the timed drill sequence and evidence fields to capture during execution.

## Pre-Flight Guardrails

1. Confirm `ENABLE_WIF_DEPLOY=true`, `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_WIF_SERVICE_ACCOUNT`, `GCP_PROJECT_ID`, and `GCP_BILLING_ACCOUNT_ID` repository variables are populated in GitHub Actions (or export valid ADC credentials, `TF_VAR_project_id`, and `TF_VAR_billing_account_id` for an isolated sandbox GCP project).
2. Populate live MongoDB Atlas and Confluent Cloud Private Service Connect (PSC) producer service attachment URIs (`TF_VAR_atlas_service_attachment_primary`, `TF_VAR_atlas_service_attachment_dr`, `TF_VAR_confluent_service_attachment_primary`, `TF_VAR_confluent_service_attachment_dr`) so `infra/gcp` forwarding rules target live cluster attachments.
3. Confirm `sandbox_monthly_budget_usd = 50` and `environment = "sandbox"` in `infra/gcp/terraform.tfvars`.
4. Record drill window start UTC timestamp before provisioning any billable cloud resources.

## Drill Execution Steps

### Step 1: Provision Sandbox Infrastructure (`terraform apply`)

Trigger `.github/workflows/cd-oidc-wif-deploy.yml` via `workflow_dispatch` with `environment=sandbox` and `action=apply`, or run the gated local script from an authenticated operator shell:

Bash:

```bash
ENABLE_WIF_DEPLOY=true ENABLE_LIVE_INFRA=1 ./scripts/deploy.sh --verb create --env sandbox --plane all --confirm-live --json
```

Windows PowerShell 5.1:

```powershell
$env:ENABLE_WIF_DEPLOY="true"; $env:ENABLE_LIVE_INFRA="1"; .\scripts\deploy.ps1 --verb create --env sandbox --plane all --confirm-live --json
```

Confirm:
- `infra/gcp`, `infra/ecosystem`, and `infra/onprem` apply cleanly with `status = "applied_live"`.
- PSC VIPs resolve strictly to `10.74.240.10` / `10.75.240.10` (Atlas) and `10.74.240.20` / `10.75.240.20` (Confluent) with zero public DB IP allowlists.
- Billing budget alerts (`$10 / $25 / $50`) and Cloud Run Direct VPC Egress (`.48.0/24`) are active.

### Step 2: Immutable Container Digest Second-Deploy Read-Back

Deploy GKE Autopilot workloads to `gke-arena-usc1` (`us-central1`) and `gke-arena-use4` (`us-east4`), deploy `ai-literacy-tutor` to Cloud Run, roll a second idempotent deploy revision, and read back running image digests:

```bash
kubectl --context=gke-arena-usc1 -n virtual-trading-arena get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.imageID}{"\n"}{end}{end}'
kubectl --context=gke-arena-use4 -n virtual-trading-arena get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.imageID}{"\n"}{end}{end}'
gcloud run services describe ai-literacy-tutor --region=us-central1 --format='value(spec.template.spec.containers[0].image)'
```

Single-Line Command:

```bash
kubectl --context=gke-arena-usc1 -n virtual-trading-arena get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.imageID}{"\n"}{end}{end}'; kubectl --context=gke-arena-use4 -n virtual-trading-arena get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.imageID}{"\n"}{end}{end}'; gcloud run services describe ai-literacy-tutor --region=us-central1 --format='value(spec.template.spec.containers[0].image)'
```

Confirm:
- Every running pod `imageID` and Cloud Run container image matches the expected `@sha256:<64-hex>` Artifact Registry digest across both deploy 1 and deploy 2.
- `runAsNonRoot: true` and `readOnlyRootFilesystem: true` security contexts pass under GKE Autopilot `restricted` Pod Security Standards.

### Step 3: Live Model Armor, Private PSC, HA VPN & Failover Drills

1. Verify baseline Global LB health (`hc-arena-readyz-3x5s` at `3 x 5s = 15s`) and HA VPN BGP/BFD (`300ms x 3 = 900ms`):
   ```bash
   gcloud compute backend-services get-health be-arena-edge --global; gcloud compute routers get-status cr-arena-usc1 --region=us-central1; gcloud compute routers get-status cr-arena-use4 --region=us-east4
   ```
2. Inject a regional primary fault (fail primary `/api/v1/readyz` and disrupt primary HA VPN tunnel) and measure wall-clock failover until Global LB routes traffic to `us-east4` within `< 45 s` RTO (`15 s` probe + drain + reconnect) with `< 5 s` AlloyDB RPO and `0` lost Confluent replay offsets.
3. Inject single-region PSC isolation in `us-central1` and confirm `us-east4` `/api/v1/readyz` stays `200 OK` (`degraded: false`) while `us-central1` serves stale-marked Memorystore Redis snapshots.
4. Send a tokenized educational turn and an adversarial advice prompt through `ai-literacy-tutor`: confirm live Vertex AI Model Armor quarantines flagged output into the HITL queue (`< 200 ms` static hint returned), simulated primary `503` failures trip the `< 15 s` breaker to `vLLM`, and MFA moderator `POST /api/v1/admin/ai-stop` halts cloud inference within `<= 50 ms` with a `36`-month WORM audit entry.

### Step 4: Scoped Labeled Teardown & Zero-Orphan Verification

Immediately upon completing Step 3 (and enforced nightly by `.github/workflows/cd-oidc-wif-deploy.yml` `03:00 UTC`), destroy all sandbox resources and verify `leftover_count == 0`:

Bash:

```bash
ENABLE_WIF_DEPLOY=true ENABLE_LIVE_INFRA=1 ./scripts/teardown.sh --verb destroy --env sandbox --plane all --confirm-live --json
```

Windows PowerShell 5.1:

```powershell
$env:ENABLE_WIF_DEPLOY="true"; $env:ENABLE_LIVE_INFRA="1"; .\scripts\teardown.ps1 --verb destroy --env sandbox --plane all --confirm-live --json
```

Confirm:
- `status == "destroyed_live"`, `query_ok == true`, `leftover_count == 0`, `exit_code == 0`.
- `gcloud asset search-all-resources --query="labels.env=sandbox AND labels.app=virtual-trading-literacy-arena"` returns zero active resources.

## Drill Execution Receipt Template

| Field | Target / Criterion | Observed Value |
|---|---|---|
| **Drill Status** | Pending Timed Sandbox Execution | `Pending Timed Sandbox Execution` |
| **Drill Window (Start / End UTC)** | Total elapsed `<= 2h` timed window | `_Pending_` |
| **GCP Sandbox Project ID** | Isolated `env=sandbox` project | `_Pending_` |
| **Terraform Apply Duration & Status** | Exit `0`, all 3 stacks applied | `_Pending_` |
| **Deployed Immutable Digests (Deploy 1 / Deploy 2)** | Identical `@sha256:...` read-back | `_Pending_` |
| **Measured Regional Failover RTO (s)** | `< 45.0s` end-to-end (`3 x 5s` probes) | `_Pending_` |
| **Measured Replay Offsets Lost & AlloyDB RPO (s)** | `0` lost offsets; `< 5.0s` RPO | `_Pending_` |
| **Measured AI Failover RTO (s) & Stop-Button (ms)** | `< 15.0s` to `vLLM`; `<= 50.0ms` halt | `_Pending_` |
| **Scoped Teardown `leftover_count`** | `0` (`query_ok: true`) | `_Pending_` |
| **Observed Sandbox Billing Spend (USD)** | `<= $50.00` monthly cap | `_Pending_` |
| **Operator Sign-Off** | Name + UTC timestamp | `_Pending_` |
