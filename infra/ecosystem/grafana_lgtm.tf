locals {
  grafana_lgtm_spec = {
    deployment_id    = random_id.ecosystem_deployment.hex
    labels           = local.ecosystem_labels
    stack_components = ["loki", "grafana", "tempo", "mimir", "prometheus"]
    retention_days   = var.observability_retention_days
    pii_scrubbing = {
      enabled        = true
      drop_raw_pii   = true
      drop_secrets   = true
      allowed_fields = ["opaque_session_token", "cohort_id", "model_route", "latency_ms"]
    }
    storage_ttl_hours = var.observability_retention_days * 24
    non_root_runtime = {
      run_as_non_root  = true
      prometheus_tmpfs = "/prometheus"
    }
  }
}

resource "terraform_data" "grafana_lgtm_config" {
  input = local.grafana_lgtm_spec
}
