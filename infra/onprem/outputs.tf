output "frr_bgp_bfd" {
  description = "Dual on-premises FRR BGP and BFD configuration."
  value       = terraform_data.frr_bgp_bfd_config.output
}

output "oneway_diode" {
  description = "One-way sanitized market-feed diode policy enforcing reverse packet DROP."
  value       = terraform_data.oneway_diode_config.output
}

output "pii_proxy_vllm" {
  description = "Sovereign on-premises PII tokenization proxy and vLLM fallback specification."
  value       = terraform_data.pii_proxy_vllm_config.output
}
