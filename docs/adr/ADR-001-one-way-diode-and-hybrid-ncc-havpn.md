# ADR-001: One-Way Market-Feed Diode and Hybrid GCP NCC HA VPN

- **Status**: Accepted
- **Scope**: Sovereign On-Premises (`10.144.0.0/16`, `ASN 65200`) and GCP Dual-Region Spokes (`us-central1` `10.74.0.0/16`, `us-east4` `10.75.0.0/16`, `ASN 65210`)

## Context

The Virtual Trading Literacy Arena streams sanitized synthetic market ticks (`VRTX-SIM`, `SOLR-SIM`, `ACME`) from sovereign on-premises infrastructure (`10.144.10.0/24`) into Google Cloud while allowing Cloud Run `ai-literacy-tutor` (`10.74.48.0/24` and `10.75.48.0/24`) to fail over privately to sovereign on-premises `vLLM` (`10.144.20.20`). Cloud workloads must never initiate reverse connections into the market-feed diode, and routing loss must converge in under 1 second.

## Decision

1. **One-Way Sanitized Market-Feed Diode (`infra/onprem/oneway_diode.tf`)**: Enforce `nftables` forward policy `drop` inside `10.144.10.0/24`, allowing only unidirectional outbound ticks to `10.74.0.0/16` and `10.75.0.0/16` (port `9092`) with `24h` local buffer retention and unconditional `DROP` on reverse packets.
2. **NCC Hub & Dual-Region VPC Spokes (`infra/gcp/ncc_havpn.tf`)**: Connect `vpc-arena-primary` (`10.74.0.0/16`) and `vpc-arena-dr` (`10.75.0.0/16`) to `ncc-arena-hub` (`ASN 65210`) in `GLOBAL` routing mode. Cloud Routers (`cr-arena-usc1`, `cr-arena-use4`) explicitly advertise `.48.0/24` Direct VPC Egress subnets so on-premises `vLLM` routes return traffic over private tunnels.
3. **Active-Active HA VPN with BFD (`300ms x 3`)**: Provision `havpn-arena-usc1` and `havpn-arena-use4` peering over `169.254.65.0/30` (Primary, priority `100`) and `169.254.66.0/30` (DR, priority `110`), with an optional `enable_4_tunnel_full_mesh` toggle adding `169.254.85.0/30` and `169.254.86.0/30`. Active BFD (`300ms` TX/RX, multiplier `3`) detects link loss in `900ms`. Dual FRR routers (`ASN 65200`) enforce `0.0.0.0/0` denial on inbound GCP route-maps.
4. **Split-Horizon Cloud DNS (`infra/gcp/psc_dns.tf`)**: Public zone `example.com.` resolves `arena.example.com` and `academy.example.com` to the anycast edge (`198.51.100.13`), while private zone `example.internal.` resolves `llm.example.internal` to `10.144.20.20` and PSC endpoints to `10.74.240.10`/`.20`.

```mermaid
flowchart TD
    subgraph onprem_zone ["Sovereign On-Premises (10.144.0.0/16 - ASN 65200)"]
        DIODE["One-Way Market-Feed Diode (10.144.10.0/24, 24h Buffer)"]
        PII["Local PII Proxy & vLLM (10.144.20.0/24, llm.example.internal -> .20)"]
        FRR["Dual FRR Edge Routers (BFD 300ms x 3, Deny 0.0.0.0/0)"]
        DIODE -->|"Unidirectional Ticks Only (Reverse DROP)"| FRR
        PII <-->|"Tokenized Context & Private vLLM"| FRR
    end

    subgraph transit_zone ["HA VPN IPsec AES-256-GCM + eBGP + BFD"]
        T1["Primary Tunnel 169.254.65.0/30 (Prio 100)"]
        T2["DR Tunnel 169.254.66.0/30 (Prio 110)"]
        T3["Optional 4-Tunnel Toggle 169.254.85-86/30"]
        FRR <-->|"eBGP + BFD 900ms"| T1
        FRR <-->|"eBGP + BFD 900ms"| T2
    end

    subgraph gcp_zone ["GCP NCC Hub (ncc-arena-hub - ASN 65210)"]
        CR1["cr-arena-usc1 (us-central1 10.74.0.0/16)"]
        CR2["cr-arena-use4 (us-east4 10.75.0.0/16)"]
        DVE["Cloud Run Direct VPC (.48.0/24 Advertised)"]
        DNS["Split-Horizon Cloud DNS (example.com / example.internal)"]
        T1 <-->|"Custom Routes + .48.0/24"| CR1
        T2 <-->|"Custom Routes + .48.0/24"| CR2
        CR1 --- DVE
        CR2 --- DVE
        DVE --> DNS
    end
```

## Consequences

- **Strict Unidirectional Market Ingestion**: Reverse TCP/UDP flows toward `10.144.10.0/24` drop at the diode boundary with zero packet leakage.
- **Sub-Second Tunnel Convergence & Private AI Return Path**: `900ms` BFD failover and explicit `.48.0/24` advertisements prevent asymmetric blackholes during `vLLM` failover.
- **Portable Cost Control**: Default 2-tunnel active-active HA VPN minimizes sandbox tunnel charges while supporting 4-tunnel expansion via a single boolean variable.

## Alternatives Considered

- **Bidirectional Exchange Bridge**: Rejected because reverse reachability into the market-feed zone violates blast-radius isolation.
- **Public HTTPS Endpoint for On-Premises `vLLM`**: Rejected to avoid exposing sovereign GPU inference endpoints on the public internet.
