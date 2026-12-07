variable "environment" {
  description = "Deployment environment label (prod, staging, or sandbox)."
  type        = string
  default     = "prod"

  validation {
    condition     = contains(["prod", "staging", "sandbox"], var.environment)
    error_message = "environment must be one of prod, staging, or sandbox."
  }
}

variable "primary_region" {
  description = "Primary GCP region for managed SaaS Private Service Connect endpoints."
  type        = string
  default     = "us-central1"
}

variable "dr_region" {
  description = "DR GCP region for managed SaaS Private Service Connect endpoints."
  type        = string
  default     = "us-east4"
}

variable "atlas_psc_vip_primary" {
  description = "Private GCP PSC VIP for MongoDB Atlas in primary region."
  type        = string
  default     = "10.74.240.10"
}

variable "atlas_psc_vip_dr" {
  description = "Private GCP PSC VIP for MongoDB Atlas in DR region."
  type        = string
  default     = "10.75.240.10"
}

variable "confluent_psc_vip_primary" {
  description = "Private GCP PSC VIP for Confluent Cloud in primary region."
  type        = string
  default     = "10.74.240.20"
}

variable "confluent_psc_vip_dr" {
  description = "Private GCP PSC VIP for Confluent Cloud in DR region."
  type        = string
  default     = "10.75.240.20"
}

variable "observability_retention_days" {
  description = "Hard telemetry retention TTL in days for OSS Grafana LGTM."
  type        = number
  default     = 30

  validation {
    condition     = var.observability_retention_days >= 1 && var.observability_retention_days <= 30
    error_message = "observability_retention_days must not exceed 30 days."
  }
}
