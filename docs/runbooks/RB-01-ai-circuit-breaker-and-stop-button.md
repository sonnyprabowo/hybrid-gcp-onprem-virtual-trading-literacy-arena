# Runbook RB-01: AI Circuit Breaker Failover and Emergency Stop-Button

- **Objective**: Verify `< 15 s` AI coach failover from Cloud Run `ai-literacy-tutor` to sovereign on-premises `vLLM` (`10.144.20.20`), trigger or clear the `<= 50 ms` operator stop-button (`POST /api/v1/admin/ai-stop`), and confirm `36-month` GCS WORM zero-PII auditing.
- **Scope**: `ai-literacy-tutor` (`us-central1` / `us-east4`), `redis-stop-usc1`, `10.144.20.20:8000/v1`, `bkt-arena-worm-audit-*`, and `arena_zero_pii_telemetry`.

## Detection & Escalation Flow

```mermaid
flowchart TD
    ALERT["Alert: Vertex AI 429/503 Surge or Moderator Safety Escalation"] --> MODE{"Moderator Stop-Button Needed?"}
    MODE -->|"Yes (<= 50ms Halt)"| STOP["POST /api/v1/admin/ai-stop (HALTED: static_hint or local_vllm)"]
    MODE -->|"No (Cloud Fault)"| CB["Breaker Attempt 1 (<= 5s) + Attempt 2 (<= 5s) -> OPEN (30s)"]
    CB -->|"Cutover <= 3.5s (Total <= 13.5s < 15s)"| VLLM["Route via .48.0/24 NCC/HA VPN to 10.144.20.20:8000/v1"]
    STOP --> VERIFY["Verify Paper Trading Unaffected & Static Hints < 200ms"]
    VLLM --> VERIFY
    VERIFY --> AUDIT["Confirm Zero-PII Entry in GCS 36-Mo WORM & BigQuery"]
```

## Step 1: Inspect Cloud Run Direct VPC Egress & Breaker Telemetry

Multi-line GCP verification commands:

```bash
gcloud run services describe "ai-literacy-tutor" \
  --project="prj-arena-app-prod" \
  --region="us-central1" \
  --format="yaml(spec.template.metadata.annotations,spec.template.vpcAccess)"
gcloud run services logs read "ai-literacy-tutor" \
  --project="prj-arena-app-prod" \
  --region="us-central1" \
  --limit=50
```

Single-Line Command:

```bash
gcloud run services describe "ai-literacy-tutor" --project="prj-arena-app-prod" --region="us-central1" --format="yaml(spec.template.metadata.annotations,spec.template.vpcAccess)"; gcloud run services logs read "ai-literacy-tutor" --project="prj-arena-app-prod" --region="us-central1" --limit=50
```

Confirm `egress: PRIVATE_RANGES_ONLY`, subnet `snet-arena-usc1-direct-vpc` (`10.74.48.0/24`), and `ONPREM_VLLM_ENDPOINT=http://10.144.20.20:8000/v1`.

## Step 2: Verify Private Return Path to Sovereign `vLLM` via Dynamic SSH Zone Discovery

Multi-line command:

```bash
ZONE=$(gcloud compute instances list --project="prj-arena-network-prod" --filter="name=vm-arena-netcheck-01" --format="value(zone)")
gcloud compute ssh "vm-arena-netcheck-01" \
  --project="prj-arena-network-prod" \
  --zone="${ZONE}" \
  --command="curl -sS --max-time 3 http://10.144.20.20:8000/v1/models"
```

Single-Line Command:

```bash
gcloud compute ssh "vm-arena-netcheck-01" --project="prj-arena-network-prod" --zone=$(gcloud compute instances list --project="prj-arena-network-prod" --filter="name=vm-arena-netcheck-01" --format="value(zone)") --command="curl -sS --max-time 3 http://10.144.20.20:8000/v1/models"
```

## Step 3: Trigger Emergency Stop-Button (`<= 50 ms`) & Audit Verification

Multi-line command:

```bash
curl -sS -X POST "https://arena.example.com/api/v1/admin/ai-stop" \
  -H "Authorization: Bearer ${MODERATOR_MFA_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"state":"HALTED","mode":"static_hint","reason":"emergency-safety-review"}'
bq query --project_id="prj-arena-app-prod" --use_legacy_sql=false \
  "SELECT ts_utc, event_kind, model_route, raw_pii_present FROM arena_zero_pii_telemetry.literacy_telemetry_30d ORDER BY ts_utc DESC LIMIT 10"
```

Single-Line Command:

```bash
curl -sS -X POST "https://arena.example.com/api/v1/admin/ai-stop" -H "Authorization: Bearer ${MODERATOR_MFA_TOKEN}" -H "Content-Type: application/json" -d '{"state":"HALTED","mode":"static_hint","reason":"emergency-safety-review"}'; bq query --project_id="prj-arena-app-prod" --use_legacy_sql=false "SELECT ts_utc, event_kind, model_route, raw_pii_present FROM arena_zero_pii_telemetry.literacy_telemetry_30d ORDER BY ts_utc DESC LIMIT 10"
```

Confirm:
- Paper order matching (`POST /api/v1/orders`) remains `200/201` while AI turns return `< 200 ms` deterministic static educational hints.
- `raw_pii_present` is `false` on every BigQuery and `36-month` GCS WORM audit entry.
