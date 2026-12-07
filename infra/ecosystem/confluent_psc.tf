locals {
  confluent_psc_spec = {
    deployment_id        = random_id.ecosystem_deployment.hex
    labels               = local.ecosystem_labels
    cloud_provider       = "GCP"
    cluster_name         = "confluent-arena-${var.environment}"
    availability         = "MULTI_ZONE"
    tls_min_version      = "TLS1_3"
    ports                = [9092, 443]
    public_ip_allowlists = []
    private_service_connect = {
      enabled                 = true
      allow_psc_global_access = true
      endpoints = [
        {
          region      = var.primary_region
          vpc_cidr    = "10.74.0.0/16"
          psc_subnet  = "10.74.240.0/24"
          private_vip = var.confluent_psc_vip_primary
          dns_name    = "kafka.arena.example.internal"
        },
        {
          region      = var.dr_region
          vpc_cidr    = "10.75.0.0/16"
          psc_subnet  = "10.75.240.0/24"
          private_vip = var.confluent_psc_vip_dr
          dns_name    = "kafka-dr.arena.example.internal"
        },
      ]
    }
    cluster_linking = {
      enabled            = true
      source_region      = var.primary_region
      destination_region = var.dr_region
      offset_sync        = true
      target_rpo_seconds = 5
      mirror_topics = [
        "arena.replay.ticks.v1",
        "arena.orders.outbox.v1",
        "arena.leaderboard.deltas.v1",
      ]
    }
  }
}

resource "terraform_data" "confluent_psc_config" {
  input = local.confluent_psc_spec
}
