variable "project_id" {
  description = "Target GCP project ID for the virtual trading literacy arena."
  type        = string
}

variable "billing_account" {
  description = "GCP billing account ID used for monthly FinOps budget alerts."
  type        = string
}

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
  description = "Primary GCP deployment region."
  type        = string
  default     = "us-central1"
}

variable "dr_region" {
  description = "Disaster recovery GCP deployment region."
  type        = string
  default     = "us-east4"
}

variable "gcp_asn" {
  description = "Private BGP ASN assigned to the GCP Network Connectivity Center Cloud Routers."
  type        = number
  default     = 65210
}

variable "onprem_asn" {
  description = "Private BGP ASN assigned to the sovereign on-premises dual FRR edge routers."
  type        = number
  default     = 65200
}

variable "enable_4_tunnel_full_mesh" {
  description = "Expand HA VPN from the 2-tunnel active-active baseline to a 4-tunnel full mesh."
  type        = bool
  default     = false
}

variable "onprem_peer_ip_primary" {
  description = "RFC 5737 documentation/peer IP for primary on-premises FRR gateway interface."
  type        = string
  default     = "198.51.100.21"
}

variable "onprem_peer_ip_dr" {
  description = "RFC 5737 documentation/peer IP for DR on-premises FRR gateway interface."
  type        = string
  default     = "198.51.100.22"
}

variable "edge_public_ip_doc" {
  description = "RFC 5737 documentation edge IP for public Cloud DNS records."
  type        = string
  default     = "198.51.100.13"
}

variable "onprem_vllm_ip" {
  description = "Private IP of the sovereign on-premises vLLM gateway."
  type        = string
  default     = "10.144.20.20"
}

variable "atlas_service_attachment_primary" {
  description = "MongoDB Atlas GCP Private Service Connect service attachment URI in primary region."
  type        = string
  default     = "projects/atlas-psc-example/regions/us-central1/serviceAttachments/atlas-primary"
}

variable "atlas_service_attachment_dr" {
  description = "MongoDB Atlas GCP Private Service Connect service attachment URI in DR region."
  type        = string
  default     = "projects/atlas-psc-example/regions/us-east4/serviceAttachments/atlas-dr"
}

variable "confluent_service_attachment_primary" {
  description = "Confluent Cloud GCP Private Service Connect service attachment URI in primary region."
  type        = string
  default     = "projects/confluent-psc-example/regions/us-central1/serviceAttachments/confluent-primary"
}

variable "confluent_service_attachment_dr" {
  description = "Confluent Cloud GCP Private Service Connect service attachment URI in DR region."
  type        = string
  default     = "projects/confluent-psc-example/regions/us-east4/serviceAttachments/confluent-dr"
}

variable "master_authorized_cidr" {
  description = "Administrative CIDR authorized to reach GKE Autopilot control plane endpoints."
  type        = string
  default     = "10.144.20.0/24"
}

variable "deletion_protection" {
  description = "Protect stateful AlloyDB and Redis resources from accidental deletion."
  type        = bool
  default     = true
}

variable "lock_worm_retention" {
  description = "Lock the 36-month GCS WORM retention policy when enabled in production."
  type        = bool
  default     = false
}

variable "monthly_budget_usd" {
  description = "Monthly GCP billing budget cap in USD for FinOps threshold alerts."
  type        = number
  default     = 50
}

variable "github_repository" {
  description = "GitHub repository slug (owner/repo) authorized for keyless OIDC WIF deployment."
  type        = string
  default     = "example-org/hybrid-gcp-onprem-virtual-trading-literacy-arena"
}

variable "tutor_container_image" {
  description = "Digest-pinned container image for the Cloud Run ai-literacy-tutor service."
  type        = string
  default     = "us-central1-docker.pkg.dev/prj-arena-app-prod/arena/ai-literacy-tutor@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
}

variable "model_armor_template_id" {
  description = "Vertex AI Model Armor template resource identifier for prompt screening."
  type        = string
  default     = "arena-literacy-safety-v1"
}

variable "kms_rotation_period" {
  description = "Cloud KMS symmetric key automatic rotation interval."
  type        = string
  default     = "7776000s"
}
