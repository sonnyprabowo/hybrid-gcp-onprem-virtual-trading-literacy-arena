locals {
  pii_proxy_vllm_spec = {
    deployment_id = random_id.onprem_deployment.hex
    labels        = local.onprem_labels
    subnet_cidr   = var.pii_vllm_subnet_cidr
    pii_tokenization_proxy = {
      bind_ip                = "10.144.20.10"
      outbound_mode          = "TOKENIZED_REDACTED_CONTEXT_ONLY"
      inbound_detokenization = true
      raw_pii_egress_allowed = false
    }
    sovereign_vllm = {
      bind_ip      = var.vllm_endpoint_ip
      port         = 8000
      api_base_url = "http://${var.vllm_endpoint_ip}:8000/v1"
      dns_name     = "llm.example.internal"
      allowed_source_cidrs = [
        "10.74.48.0/24",
        "10.75.48.0/24",
        var.pii_vllm_subnet_cidr,
      ]
      fallback_traffic_cap_pct = 5
      failover_rto_target_sec  = 15
    }
  }
}

resource "terraform_data" "pii_proxy_vllm_config" {
  input = local.pii_proxy_vllm_spec
}
