# Cloud KMS CMEK Keys (Primary, DR, and Dual-Region Audit)
resource "google_kms_key_ring" "primary" {
  name       = "kr-arena-usc1"
  location   = var.primary_region
  depends_on = [google_project_service.enabled_apis]
}

resource "google_kms_crypto_key" "primary" {
  name            = "ck-arena-usc1-cmek"
  key_ring        = google_kms_key_ring.primary.id
  rotation_period = var.kms_rotation_period
  labels          = local.common_labels

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_kms_key_ring" "dr" {
  name       = "kr-arena-use4"
  location   = var.dr_region
  depends_on = [google_project_service.enabled_apis]
}

resource "google_kms_crypto_key" "dr" {
  name            = "ck-arena-use4-cmek"
  key_ring        = google_kms_key_ring.dr.id
  rotation_period = var.kms_rotation_period
  labels          = local.common_labels

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_kms_key_ring" "audit_us" {
  name       = "kr-arena-us-audit"
  location   = "us"
  depends_on = [google_project_service.enabled_apis]
}

resource "google_kms_crypto_key" "audit_us" {
  name            = "ck-arena-us-worm-cmek"
  key_ring        = google_kms_key_ring.audit_us.id
  rotation_period = var.kms_rotation_period
  labels          = local.common_labels

  lifecycle {
    prevent_destroy = true
  }
}

resource "random_password" "alloydb_admin" {
  length  = 28
  special = true
}

# AlloyDB for PostgreSQL HA Primary + Cross-Region Secondary & Read Pool
resource "google_alloydb_cluster" "primary" {
  cluster_id       = "alloydb-arena-usc1"
  location         = var.primary_region
  database_version = "POSTGRES_16"
  deletion_policy  = var.deletion_protection ? "DEFAULT" : "FORCE"
  labels           = local.common_labels

  network_config {
    network = google_compute_network.primary.id
  }

  initial_user {
    user     = "arena_admin"
    password = random_password.alloydb_admin.result
  }

  encryption_config {
    kms_key_name = google_kms_crypto_key.primary.id
  }

  continuous_backup_config {
    enabled              = true
    recovery_window_days = 14

    encryption_config {
      kms_key_name = google_kms_crypto_key.primary.id
    }
  }

  automated_backup_policy {
    location      = var.primary_region
    backup_window = "3600s"
    enabled       = true

    weekly_schedule {
      days_of_week = ["SUNDAY", "WEDNESDAY"]
      start_times {
        hours   = 3
        minutes = 0
      }
    }

    quantity_based_retention {
      count = 14
    }

    encryption_config {
      kms_key_name = google_kms_crypto_key.primary.id
    }
  }

  depends_on = [google_service_networking_connection.primary_psa]
}

resource "google_alloydb_instance" "primary" {
  cluster           = google_alloydb_cluster.primary.name
  instance_id       = "alloydb-arena-usc1-primary"
  instance_type     = "PRIMARY"
  availability_type = "REGIONAL"
  labels            = local.common_labels

  machine_config {
    cpu_count = 4
  }
}

resource "google_alloydb_cluster" "dr" {
  cluster_id       = "alloydb-arena-use4"
  location         = var.dr_region
  cluster_type     = "SECONDARY"
  database_version = "POSTGRES_16"
  deletion_policy  = var.deletion_protection ? "DEFAULT" : "FORCE"
  labels           = local.common_labels

  network_config {
    network = google_compute_network.dr.id
  }

  secondary_config {
    primary_cluster_name = google_alloydb_cluster.primary.name
  }

  encryption_config {
    kms_key_name = google_kms_crypto_key.dr.id
  }

  continuous_backup_config {
    enabled              = true
    recovery_window_days = 14

    encryption_config {
      kms_key_name = google_kms_crypto_key.dr.id
    }
  }

  depends_on = [
    google_alloydb_instance.primary,
    google_service_networking_connection.dr_psa,
  ]
}

resource "google_alloydb_instance" "dr_secondary" {
  cluster           = google_alloydb_cluster.dr.name
  instance_id       = "alloydb-arena-use4-secondary"
  instance_type     = "SECONDARY"
  availability_type = "REGIONAL"
  labels            = local.common_labels

  machine_config {
    cpu_count = 4
  }
}

resource "google_alloydb_instance" "dr_read_pool" {
  cluster       = google_alloydb_cluster.dr.name
  instance_id   = "alloydb-arena-use4-readpool"
  instance_type = "READ_POOL"
  labels        = local.common_labels

  machine_config {
    cpu_count = 2
  }

  read_pool_config {
    node_count = 2
  }

  depends_on = [google_alloydb_instance.dr_secondary]
}

# Regional Memorystore Redis Clusters (TLS SERVER_AUTHENTICATION + IAM Auth)
resource "google_redis_cluster" "primary" {
  name                        = "redis-arena-usc1"
  region                      = var.primary_region
  shard_count                 = 3
  replica_count               = 1
  node_type                   = "REDIS_SHARED_CORE_NANO"
  transit_encryption_mode     = "TRANSIT_ENCRYPTION_MODE_SERVER_AUTHENTICATION"
  authorization_mode          = "AUTH_MODE_IAM_AUTH"
  deletion_protection_enabled = var.deletion_protection

  psc_configs {
    network = google_compute_network.primary.id
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_redis_cluster" "dr" {
  name                        = "redis-arena-use4"
  region                      = var.dr_region
  shard_count                 = 3
  replica_count               = 1
  node_type                   = "REDIS_SHARED_CORE_NANO"
  transit_encryption_mode     = "TRANSIT_ENCRYPTION_MODE_SERVER_AUTHENTICATION"
  authorization_mode          = "AUTH_MODE_IAM_AUTH"
  deletion_protection_enabled = var.deletion_protection

  psc_configs {
    network = google_compute_network.dr.id
  }

  depends_on = [google_project_service.enabled_apis]
}

# Regional Memorystore Redis Instance Fallback Config (auth_enabled = true)
resource "google_redis_instance" "stop_button_cache_primary" {
  name                    = "redis-stop-usc1"
  region                  = var.primary_region
  tier                    = "STANDARD_HA"
  memory_size_gb          = 1
  redis_version           = "REDIS_7_2"
  authorized_network      = google_compute_network.primary.id
  connect_mode            = "PRIVATE_SERVICE_ACCESS"
  transit_encryption_mode = "SERVER_AUTHENTICATION"
  auth_enabled            = true
  customer_managed_key    = google_kms_crypto_key.primary.id
  labels                  = local.common_labels

  depends_on = [google_service_networking_connection.primary_psa]
}
