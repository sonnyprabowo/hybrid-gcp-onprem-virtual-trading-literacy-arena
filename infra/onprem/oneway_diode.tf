locals {
  oneway_diode_nftables = <<-EOT
    table inet arena_market_diode {
      chain forward {
        type filter hook forward priority 0; policy drop;
        ip saddr ${var.diode_subnet_cidr} ip daddr { 10.74.0.0/16, 10.75.0.0/16 } tcp dport 9092 accept
        ip daddr ${var.diode_subnet_cidr} counter drop
      }
    }
  EOT

  oneway_diode_spec = {
    deployment_id         = random_id.onprem_deployment.hex
    labels                = local.onprem_labels
    diode_subnet_cidr     = var.diode_subnet_cidr
    direction             = "UNIDIRECTIONAL_OUTBOUND_ONLY"
    reverse_packet_action = "DROP"
    allowed_tickers       = ["VRTX-SIM", "SOLR-SIM", "ACME"]
    buffer_retention_h    = 24
    monotonic_seq_id      = true
    nftables_policy       = local.oneway_diode_nftables
  }
}

resource "terraform_data" "oneway_diode_config" {
  input = local.oneway_diode_spec
}
