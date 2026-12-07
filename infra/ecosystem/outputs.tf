output "mongodb_atlas_psc" {
  description = "Private GCP PSC configuration for MongoDB Atlas."
  value       = terraform_data.mongodb_atlas_psc_config.output
}

output "confluent_psc" {
  description = "Private GCP PSC and Cluster Linking configuration for Confluent Cloud."
  value       = terraform_data.confluent_psc_config.output
}

output "grafana_lgtm" {
  description = "Zero-PII OSS Grafana LGTM observability configuration with 30-day hard TTL."
  value       = terraform_data.grafana_lgtm_config.output
}
