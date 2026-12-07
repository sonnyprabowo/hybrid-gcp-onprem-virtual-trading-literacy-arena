# Runbook RB-03: Timed Sandbox FinOps Guardrails and Label-Scoped Teardown

- **Objective**: Keep offline CI at `$0.00/mo`, enforce the `<= $50.00/mo` timed sandbox ceiling (`$10 / $25 / $50` Cloud Billing Budgets), and execute fail-closed label-scoped teardown leaving `0` orphan billed resources.
- **Scope**: `infra/gcp/storage_bigquery_finops.tf` (`arena-finops-budget-*`), `.github/workflows/cd-oidc-wif-deploy.yml`, `scripts/deploy.{sh,ps1}`, and `scripts/teardown.{sh,ps1}`.

## FinOps Budget & Teardown Flow

```mermaid
flowchart TD
    TRIG["Manual workflow_dispatch (ENABLE_WIF_DEPLOY=true) or Local Sandbox Drill"] --> BUD["Check Cloud Billing Budget ($10 / $25 / $50 Thresholds)"]
    BUD -->|"Spend >= $50 or TTL Expired"| TEAR["Run Label-Scoped Teardown (env=sandbox, app=virtual-trading-literacy-arena)"]
    TEAR --> QUERY["Verify Zero Orphan Compute/SQL/Redis/LB Resources"]
    QUERY -->|"Orphans == 0"| DONE["Emit Clean Teardown Receipt ($0.00 Ongoing Sandbox Burn)"]
    QUERY -->|"Orphans > 0"| FAIL["Fail Closed (Non-Zero Exit) & Remediate Residual Labels"]
```

## Step 1: Preview Offline Plan & Audit Sandbox Budget Thresholds

Multi-line command:

```bash
./scripts/deploy.sh --verb preview --plane all --env offline --json
gcloud billing budgets list --billing-account="${GCP_BILLING_ACCOUNT}" --format="table(displayName,amount.specifiedAmount.units,thresholdRules[].thresholdPercent)"
```

Single-Line Command:

```bash
./scripts/deploy.sh --verb preview --plane all --env offline --json; gcloud billing budgets list --billing-account="${GCP_BILLING_ACCOUNT}" --format="table(displayName,amount.specifiedAmount.units,thresholdRules[].thresholdPercent)"
```

## Step 2: Inspect Strictly Labeled Sandbox Resources

Multi-line command:

```bash
gcloud asset search-all-resources \
  --scope="projects/${GCP_PROJECT_ID}" \
  --query="labels.app=virtual-trading-literacy-arena AND labels.env=sandbox" \
  --format="table(name,assetType,location)"
```

Single-Line Command:

```bash
gcloud asset search-all-resources --scope="projects/${GCP_PROJECT_ID}" --query="labels.app=virtual-trading-literacy-arena AND labels.env=sandbox" --format="table(name,assetType,location)"
```

## Step 3: Execute Fail-Closed Label-Scoped Teardown (Bash & PowerShell 5.1)

Multi-line Bash command:

```bash
./scripts/teardown.sh --verb destroy --env sandbox --confirm-live --json
gcloud asset search-all-resources \
  --scope="projects/${GCP_PROJECT_ID}" \
  --query="labels.app=virtual-trading-literacy-arena AND labels.env=sandbox" \
  --format="value(name)"
```

Single-Line Command:

```bash
./scripts/teardown.sh --verb destroy --env sandbox --confirm-live --json; gcloud asset search-all-resources --scope="projects/${GCP_PROJECT_ID}" --query="labels.app=virtual-trading-literacy-arena AND labels.env=sandbox" --format="value(name)"
```

Windows PowerShell 5.1 Single-Line Command:

```powershell
.\scripts\teardown.ps1 --verb destroy --env sandbox --confirm-live --json; if ($?) { gcloud asset search-all-resources --scope="projects/$env:GCP_PROJECT_ID" --query="labels.app=virtual-trading-literacy-arena AND labels.env=sandbox" --format="value(name)" }
```

- **Fail-Closed Rule**: Never run teardown without `labels.app=virtual-trading-literacy-arena AND labels.env=sandbox`. Any non-empty post-teardown asset listing fails the drill gate.
