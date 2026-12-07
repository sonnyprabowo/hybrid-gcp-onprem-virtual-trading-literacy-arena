# Dual-Region GKE Autopilot Clusters
resource "google_container_cluster" "primary" {
  # checkov:skip=CKV_GCP_12:GKE Autopilot enables Dataplane V2 NetworkPolicy natively and disallows legacy network_policy blocks.
  # checkov:skip=CKV_GCP_13:GKE Autopilot enforces Workload Identity and manages node-level auth natively.
  # checkov:skip=CKV_GCP_61:GKE Autopilot enables Dataplane V2 intranode visibility natively alongside subnet VPC Flow Logs.
  # checkov:skip=CKV_GCP_69:GKE Autopilot enforces the GKE Metadata Server natively and disallows manual node_config blocks.
  name                = "gke-arena-usc1"
  location            = var.primary_region
  enable_autopilot    = true
  network             = google_compute_network.primary.id
  subnetwork          = google_compute_subnetwork.primary_gke.id
  deletion_protection = var.deletion_protection
  resource_labels     = local.common_labels

  authenticator_groups_config {
    security_group = "gke-security-groups@example.com"
  }

  release_channel {
    channel = "REGULAR"
  }

  ip_allocation_policy {
    cluster_secondary_range_name  = "gke-pods-primary"
    services_secondary_range_name = "gke-services-primary"
  }

  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.74.0/28"
  }

  master_authorized_networks_config {
    cidr_blocks {
      cidr_block   = var.master_authorized_cidr
      display_name = "onprem-admin-subnet"
    }
  }

  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  database_encryption {
    state    = "ENCRYPTED"
    key_name = google_kms_crypto_key.primary.id
  }

  binary_authorization {
    evaluation_mode = "PROJECT_SINGLETON_POLICY_ENFORCE"
  }

  logging_config {
    enable_components = ["SYSTEM_COMPONENTS", "WORKLOADS"]
  }

  monitoring_config {
    enable_components = ["SYSTEM_COMPONENTS"]
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_container_cluster" "dr" {
  # checkov:skip=CKV_GCP_12:GKE Autopilot enables Dataplane V2 NetworkPolicy natively and disallows legacy network_policy blocks.
  # checkov:skip=CKV_GCP_13:GKE Autopilot enforces Workload Identity and manages node-level auth natively.
  # checkov:skip=CKV_GCP_61:GKE Autopilot enables Dataplane V2 intranode visibility natively alongside subnet VPC Flow Logs.
  # checkov:skip=CKV_GCP_69:GKE Autopilot enforces the GKE Metadata Server natively and disallows manual node_config blocks.
  name                = "gke-arena-use4"
  location            = var.dr_region
  enable_autopilot    = true
  network             = google_compute_network.dr.id
  subnetwork          = google_compute_subnetwork.dr_gke.id
  deletion_protection = var.deletion_protection
  resource_labels     = local.common_labels

  authenticator_groups_config {
    security_group = "gke-security-groups@example.com"
  }

  release_channel {
    channel = "REGULAR"
  }

  ip_allocation_policy {
    cluster_secondary_range_name  = "gke-pods-dr"
    services_secondary_range_name = "gke-services-dr"
  }

  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.75.0/28"
  }

  master_authorized_networks_config {
    cidr_blocks {
      cidr_block   = var.master_authorized_cidr
      display_name = "onprem-admin-subnet"
    }
  }

  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  database_encryption {
    state    = "ENCRYPTED"
    key_name = google_kms_crypto_key.dr.id
  }

  binary_authorization {
    evaluation_mode = "PROJECT_SINGLETON_POLICY_ENFORCE"
  }

  logging_config {
    enable_components = ["SYSTEM_COMPONENTS", "WORKLOADS"]
  }

  monitoring_config {
    enable_components = ["SYSTEM_COMPONENTS"]
  }

  depends_on = [google_project_service.enabled_apis]
}

# Global External Application Load Balancer (3 x 5s probes), Cloud CDN & Cloud Armor WAF
resource "google_compute_global_address" "edge_anycast" {
  name       = "ip-arena-edge-anycast"
  depends_on = [google_project_service.enabled_apis]
}

resource "google_compute_health_check" "arena_readyz" {
  name                = "hc-arena-readyz-3x5s"
  check_interval_sec  = 5
  timeout_sec         = 3
  healthy_threshold   = 2
  unhealthy_threshold = 3

  http_health_check {
    port         = 8080
    request_path = "/api/v1/readyz"
  }

  log_config {
    enable = true
  }
}

resource "google_compute_security_policy" "arena_waf" {
  name        = "waf-arena-anti-bot"
  description = "Cloud Armor WAF policy with anti-bot rate limiting and OWASP rules."

  rule {
    action   = "throttle"
    priority = 1000

    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }

    rate_limit_options {
      conform_action = "allow"
      exceed_action  = "deny(429)"
      enforce_on_key = "IP"

      rate_limit_threshold {
        count        = 120
        interval_sec = 60
      }
    }
  }

  rule {
    action   = "deny(403)"
    priority = 1500

    match {
      expr {
        expression = "evaluatePreconfiguredExpr('cve-canary')"
      }
    }
  }

  rule {
    action   = "deny(403)"
    priority = 2000

    match {
      expr {
        expression = "evaluatePreconfiguredExpr('sqli-v33-stable') || evaluatePreconfiguredExpr('xss-v33-stable')"
      }
    }
  }

  rule {
    action   = "allow"
    priority = 2147483647

    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }
  }
}

resource "google_compute_backend_service" "arena_edge" {
  name                  = "be-arena-edge"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  protocol              = "HTTP"
  port_name             = "http"
  timeout_sec           = 30
  enable_cdn            = true
  health_checks         = [google_compute_health_check.arena_readyz.id]
  security_policy       = google_compute_security_policy.arena_waf.id

  cdn_policy {
    cache_mode                   = "CACHE_ALL_STATIC"
    default_ttl                  = 300
    max_ttl                      = 3600
    signed_url_cache_max_age_sec = 0
  }

  log_config {
    enable      = true
    sample_rate = 1.0
  }
}

resource "google_compute_url_map" "arena_edge" {
  name            = "um-arena-edge"
  default_service = google_compute_backend_service.arena_edge.id
}

resource "google_compute_managed_ssl_certificate" "arena_edge" {
  name = "cert-arena-edge"

  managed {
    domains = ["arena.example.com", "academy.example.com"]
  }
}

resource "google_compute_ssl_policy" "arena_tls" {
  name            = "sp-arena-tls12-modern"
  profile         = "MODERN"
  min_tls_version = "TLS_1_2"
}

resource "google_compute_target_https_proxy" "arena_edge" {
  name             = "thp-arena-edge"
  url_map          = google_compute_url_map.arena_edge.id
  ssl_certificates = [google_compute_managed_ssl_certificate.arena_edge.id]
  ssl_policy       = google_compute_ssl_policy.arena_tls.id
}

resource "google_compute_global_forwarding_rule" "arena_edge_https" {
  name                  = "fr-arena-edge-https"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.edge_anycast.address
  port_range            = "443"
  target                = google_compute_target_https_proxy.arena_edge.id
}
