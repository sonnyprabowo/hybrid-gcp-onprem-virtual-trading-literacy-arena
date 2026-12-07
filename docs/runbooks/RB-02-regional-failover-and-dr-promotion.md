# Runbook RB-02: Regional Failover and Dual-Region DR Promotion

- **Objective**: Detect primary-region (`us-central1`) tunnel or cluster outages via BFD (`300ms x 3 = 900ms`) and GCLB (`3 x 5s = 15s`), promote `us-east4` DR within `< 45 s` RTO (`<= 35 s` worst-case) and `< 5 s` RPO, and validate AlloyDB/Confluent/PSC parity before failback.
- **Scope**: `ncc-arena-hub`, `cr-arena-usc1` / `cr-arena-use4`, `be-arena-edge` (`hc-arena-readyz-3x5s`), `gke-arena-usc1` / `gke-arena-use4`, `alloydb-arena-usc1` / `alloydb-arena-use4`, and PSC rules `psc-fr-*`.

## Detection & Promotion Flow

```mermaid
flowchart TD
    START["Alert: Primary Tunnel Down or /api/v1/readyz 503"] --> BFD{"BFD 300ms x 3 Expired (900ms)?"}
    BFD -->|"Yes"| BGP["FRR Shifts 169.254.65.0/30 -> 169.254.66.0/30 (Prio 110)"]
    BFD -->|"No (Cluster Fault)"| PROBE["GCLB Probe hc-arena-readyz-3x5s (3 x 5s = 15s)"]
    BGP --> PROBE
    PROBE -->|"3 Consecutive Failures"| SHIFT["Zonal Endpoints Drain to us-east4 (<= 10s)"]
    SHIFT --> RESYNC["WS/SSE Replay Resume (0 Lost Offsets) & AlloyDB CRR (< 5s RPO)"]
    RESYNC --> GUARD["Verify DR /api/v1/readyz & Hold Primary Failback >= 5 Min"]
```

## Step 1: Inspect GCLB Health, NCC Spokes, BGP/BFD Peers & PSC Rules

Multi-line GCP verification commands:

```bash
gcloud compute backend-services get-health "be-arena-edge" --project="prj-arena-app-prod" --global
gcloud network-connectivity hubs list-spokes "ncc-arena-hub" --project="prj-arena-network-prod" --format="table(name,state,spokeType)"
gcloud compute routers get-status "cr-arena-usc1" --project="prj-arena-network-prod" --region="us-central1"
gcloud compute routers get-status "cr-arena-use4" --project="prj-arena-network-prod" --region="us-east4"
gcloud compute forwarding-rules list --project="prj-arena-network-prod" --filter="target~serviceAttachments" --format="table(name,region,IPAddress,allowPscGlobalAccess)"
```

Single-Line Command:

```bash
gcloud compute backend-services get-health "be-arena-edge" --project="prj-arena-app-prod" --global; gcloud network-connectivity hubs list-spokes "ncc-arena-hub" --project="prj-arena-network-prod" --format="table(name,state,spokeType)"; gcloud compute routers get-status "cr-arena-usc1" --project="prj-arena-network-prod" --region="us-central1"; gcloud compute routers get-status "cr-arena-use4" --project="prj-arena-network-prod" --region="us-east4"; gcloud compute forwarding-rules list --project="prj-arena-network-prod" --filter="target~serviceAttachments" --format="table(name,region,IPAddress,allowPscGlobalAccess)"
```

## Step 2: Inspect On-Premises FRR Route-Maps & BFD via Dynamic SSH Zone Lookup

Multi-line command:

```bash
ZONE=$(gcloud compute instances list --project="prj-arena-network-prod" --filter="name=vm-arena-netcheck-01" --format="value(zone)")
gcloud compute ssh "vm-arena-netcheck-01" \
  --project="prj-arena-network-prod" \
  --zone="${ZONE}" \
  --command="sudo vtysh -c 'show bfd peers brief' -c 'show ip bgp summary' -c 'show ip route bgp'"
```

Single-Line Command:

```bash
gcloud compute ssh "vm-arena-netcheck-01" --project="prj-arena-network-prod" --zone=$(gcloud compute instances list --project="prj-arena-network-prod" --filter="name=vm-arena-netcheck-01" --format="value(zone)") --command="sudo vtysh -c 'show bfd peers brief' -c 'show ip bgp summary' -c 'show ip route bgp'"
```

Confirm `0.0.0.0/0` remains denied and both `10.74.48.0/24` and `10.75.48.0/24` Direct VPC Egress prefixes are learned over `169.254.66.1` during DR routing.

## Step 3: Verify DR GKE Readiness & AlloyDB Cross-Region Read Pool

Multi-line command:

```bash
kubectl --context="gke-arena-use4" -n arena get pods
kubectl --context="gke-arena-use4" -n arena exec deploy/paper-matching-engine -- wget -qO- http://127.0.0.1:8080/api/v1/readyz
gcloud alloydb clusters describe "alloydb-arena-use4" --project="prj-arena-app-prod" --region="us-east4" --format="yaml(state,clusterType,secondaryConfig)"
```

Single-Line Command:

```bash
kubectl --context="gke-arena-use4" -n arena get pods; kubectl --context="gke-arena-use4" -n arena exec deploy/paper-matching-engine -- wget -qO- http://127.0.0.1:8080/api/v1/readyz; gcloud alloydb clusters describe "alloydb-arena-use4" --project="prj-arena-app-prod" --region="us-east4" --format="yaml(state,clusterType,secondaryConfig)"
```

- **Failback Guard**: Keep primary out of rotation until BFD peers remain `Up` for `>= 5` minutes and `hc-arena-readyz-3x5s` passes `healthy_threshold = 2`.
