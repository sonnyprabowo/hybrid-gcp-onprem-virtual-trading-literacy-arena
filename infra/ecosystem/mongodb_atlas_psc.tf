resource "random_id" "ecosystem_deployment" {
  byte_length = 4
}

locals {
  ecosystem_labels = {
    app = "virtual-trading-literacy-arena"
    env = var.environment
  }

  mongodb_atlas_psc_spec = {
    deployment_id           = random_id.ecosystem_deployment.hex
    labels                  = local.ecosystem_labels
    cloud_provider          = "GCP"
    cluster_name            = "atlas-arena-${var.environment}"
    cluster_type            = "REPLICASET"
    write_concern           = "majority"
    tls_min_version         = "TLS1_3"
    port                    = 27017
    continuous_backup       = true
    cmek_encryption_at_rest = true
    public_ip_access_lists  = []
    private_service_connect = {
      enabled                 = true
      allow_psc_global_access = true
      endpoints = [
        {
          region      = var.primary_region
          vpc_cidr    = "10.74.0.0/16"
          psc_subnet  = "10.74.240.0/24"
          private_vip = var.atlas_psc_vip_primary
          dns_name    = "arena.example.internal"
        },
        {
          region      = var.dr_region
          vpc_cidr    = "10.75.0.0/16"
          psc_subnet  = "10.75.240.0/24"
          private_vip = var.atlas_psc_vip_dr
          dns_name    = "atlas-dr.arena.example.internal"
        },
      ]
    }
    collections = {
      courses         = { schema_version = "v1", occ_version_field = "version" }
      quizzes         = { schema_version = "v1", occ_version_field = "version" }
      badges          = { schema_version = "v1", dsar_hard_delete = true }
      hitl_queue      = { schema_version = "v1", ttl_days = 30, raw_pii_allowed = false }
      tournament_rule = { schema_version = "v1", occ_version_field = "version" }
    }
  }
}

resource "terraform_data" "mongodb_atlas_psc_config" {
  input = local.mongodb_atlas_psc_spec
}
