output "ncc_hub_id" {
  description = "Resource ID of the Network Connectivity Center hub."
  value       = google_network_connectivity_hub.arena.id
}

output "primary_vpc_id" {
  description = "Primary region VPC network resource ID."
  value       = google_compute_network.primary.id
}

output "dr_vpc_id" {
  description = "DR region VPC network resource ID."
  value       = google_compute_network.dr.id
}

output "psc_endpoints" {
  description = "Private GCP PSC internal VIPs for MongoDB Atlas and Confluent Cloud."
  value = {
    atlas_primary     = google_compute_address.psc_atlas_primary.address
    atlas_dr          = google_compute_address.psc_atlas_dr.address
    confluent_primary = google_compute_address.psc_confluent_primary.address
    confluent_dr      = google_compute_address.psc_confluent_dr.address
  }
}

output "edge_anycast_ip" {
  description = "Global External Application Load Balancer anycast IP address."
  value       = google_compute_global_address.edge_anycast.address
}

output "worm_audit_bucket" {
  description = "GCS Dual-Region 36-month WORM audit bucket name."
  value       = google_storage_bucket.worm_audit.name
}

output "workload_identity_provider" {
  description = "GitHub Actions OIDC Workload Identity Provider resource name."
  value       = google_iam_workload_identity_pool_provider.github.name
}
