variable "environment" {
  description = "Deployment environment label (prod, staging, or sandbox)."
  type        = string
  default     = "prod"

  validation {
    condition     = contains(["prod", "staging", "sandbox"], var.environment)
    error_message = "environment must be one of prod, staging, or sandbox."
  }
}

variable "onprem_asn" {
  description = "Private BGP ASN for the dual on-premises FRR edge routers."
  type        = number
  default     = 65200
}

variable "gcp_asn" {
  description = "Private BGP ASN for the remote GCP NCC Cloud Routers."
  type        = number
  default     = 65210
}

variable "enable_4_tunnel_full_mesh" {
  description = "Enable 4-tunnel full-mesh BGP/BFD neighbor expansion."
  type        = bool
  default     = false
}

variable "diode_subnet_cidr" {
  description = "Sovereign on-premises one-way market-feed diode subnet CIDR."
  type        = string
  default     = "10.144.10.0/24"
}

variable "pii_vllm_subnet_cidr" {
  description = "Sovereign on-premises PII tokenization proxy and vLLM subnet CIDR."
  type        = string
  default     = "10.144.20.0/24"
}

variable "vllm_endpoint_ip" {
  description = "Private IP address of the sovereign on-premises vLLM GPU gateway."
  type        = string
  default     = "10.144.20.20"
}
