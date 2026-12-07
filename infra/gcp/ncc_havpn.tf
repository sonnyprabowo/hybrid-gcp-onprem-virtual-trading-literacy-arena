locals {
  common_labels = {
    app = "virtual-trading-literacy-arena"
    env = var.environment
  }

  required_gcp_services = toset([
    "compute.googleapis.com",
    "networkconnectivity.googleapis.com",
    "dns.googleapis.com",
    "container.googleapis.com",
    "alloydb.googleapis.com",
    "redis.googleapis.com",
    "run.googleapis.com",
    "aiplatform.googleapis.com",
    "modelarmor.googleapis.com",
    "cloudkms.googleapis.com",
    "storage.googleapis.com",
    "bigquery.googleapis.com",
    "billingbudgets.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "servicenetworking.googleapis.com",
  ])
}

resource "google_project_service" "enabled_apis" {
  for_each           = local.required_gcp_services
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "random_password" "ha_vpn_shared_secret" {
  length  = 32
  special = false
}

resource "google_network_connectivity_hub" "arena" {
  name        = "ncc-arena-hub"
  description = "Hybrid transit hub connecting dual-region GCP spokes and on-premises FRR."
  labels      = local.common_labels
  depends_on  = [google_project_service.enabled_apis]
}

resource "google_compute_network" "primary" {
  name                    = "vpc-arena-primary"
  auto_create_subnetworks = false
  routing_mode            = "GLOBAL"
  depends_on              = [google_project_service.enabled_apis]
}

resource "google_compute_network" "dr" {
  name                    = "vpc-arena-dr"
  auto_create_subnetworks = false
  routing_mode            = "GLOBAL"
  depends_on              = [google_project_service.enabled_apis]
}

resource "google_compute_firewall" "primary_allow_gclb_probes" {
  name          = "fw-arena-primary-allow-gclb-probes"
  network       = google_compute_network.primary.name
  direction     = "INGRESS"
  priority      = 1000
  source_ranges = ["130.211.0.0/22", "35.191.0.0/16"]

  allow {
    protocol = "tcp"
    ports    = ["8080"]
  }

  log_config {
    metadata = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_firewall" "dr_allow_gclb_probes" {
  name          = "fw-arena-dr-allow-gclb-probes"
  network       = google_compute_network.dr.name
  direction     = "INGRESS"
  priority      = 1000
  source_ranges = ["130.211.0.0/22", "35.191.0.0/16"]

  allow {
    protocol = "tcp"
    ports    = ["8080"]
  }

  log_config {
    metadata = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_subnetwork" "primary_gke" {
  name                     = "snet-arena-usc1-gke"
  ip_cidr_range            = "10.74.0.0/20"
  region                   = var.primary_region
  network                  = google_compute_network.primary.id
  private_ip_google_access = true

  secondary_ip_range {
    range_name    = "gke-pods-primary"
    ip_cidr_range = "10.74.128.0/18"
  }

  secondary_ip_range {
    range_name    = "gke-services-primary"
    ip_cidr_range = "10.74.192.0/20"
  }

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_subnetwork" "primary_direct_vpc" {
  name                     = "snet-arena-usc1-direct-vpc"
  ip_cidr_range            = "10.74.48.0/24"
  region                   = var.primary_region
  network                  = google_compute_network.primary.id
  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_subnetwork" "primary_data" {
  name                     = "snet-arena-usc1-data"
  ip_cidr_range            = "10.74.64.0/24"
  region                   = var.primary_region
  network                  = google_compute_network.primary.id
  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_subnetwork" "primary_psc" {
  name                     = "snet-arena-usc1-psc"
  ip_cidr_range            = "10.74.240.0/24"
  region                   = var.primary_region
  network                  = google_compute_network.primary.id
  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_subnetwork" "dr_gke" {
  name                     = "snet-arena-use4-gke"
  ip_cidr_range            = "10.75.0.0/20"
  region                   = var.dr_region
  network                  = google_compute_network.dr.id
  private_ip_google_access = true

  secondary_ip_range {
    range_name    = "gke-pods-dr"
    ip_cidr_range = "10.75.128.0/18"
  }

  secondary_ip_range {
    range_name    = "gke-services-dr"
    ip_cidr_range = "10.75.192.0/20"
  }

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_subnetwork" "dr_direct_vpc" {
  name                     = "snet-arena-use4-direct-vpc"
  ip_cidr_range            = "10.75.48.0/24"
  region                   = var.dr_region
  network                  = google_compute_network.dr.id
  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_subnetwork" "dr_data" {
  name                     = "snet-arena-use4-data"
  ip_cidr_range            = "10.75.64.0/24"
  region                   = var.dr_region
  network                  = google_compute_network.dr.id
  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_compute_subnetwork" "dr_psc" {
  name                     = "snet-arena-use4-psc"
  ip_cidr_range            = "10.75.240.0/24"
  region                   = var.dr_region
  network                  = google_compute_network.dr.id
  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_SEC"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }
}

resource "google_network_connectivity_spoke" "primary_vpc" {
  name     = "spoke-arena-primary"
  location = "global"
  hub      = google_network_connectivity_hub.arena.id
  labels   = local.common_labels

  linked_vpc_network {
    uri = google_compute_network.primary.self_link
  }
}

resource "google_network_connectivity_spoke" "dr_vpc" {
  name     = "spoke-arena-dr"
  location = "global"
  hub      = google_network_connectivity_hub.arena.id
  labels   = local.common_labels

  linked_vpc_network {
    uri = google_compute_network.dr.self_link
  }
}

resource "google_compute_router" "primary" {
  name    = "cr-arena-usc1"
  region  = var.primary_region
  network = google_compute_network.primary.id

  bgp {
    asn               = var.gcp_asn
    advertise_mode    = "CUSTOM"
    advertised_groups = ["ALL_SUBNETS"]

    advertised_ip_ranges {
      range       = "10.74.0.0/16"
      description = "Primary arena spoke summary"
    }

    advertised_ip_ranges {
      range       = "10.74.48.0/24"
      description = "Cloud Run Direct VPC Egress primary return path to on-prem vLLM"
    }
  }
}

resource "google_compute_router" "dr" {
  name    = "cr-arena-use4"
  region  = var.dr_region
  network = google_compute_network.dr.id

  bgp {
    asn               = var.gcp_asn
    advertise_mode    = "CUSTOM"
    advertised_groups = ["ALL_SUBNETS"]

    advertised_ip_ranges {
      range       = "10.75.0.0/16"
      description = "DR arena spoke summary"
    }

    advertised_ip_ranges {
      range       = "10.75.48.0/24"
      description = "Cloud Run Direct VPC Egress DR return path to on-prem vLLM"
    }
  }
}

resource "google_compute_ha_vpn_gateway" "primary" {
  name    = "havpn-arena-usc1"
  region  = var.primary_region
  network = google_compute_network.primary.id
}

resource "google_compute_ha_vpn_gateway" "dr" {
  name    = "havpn-arena-use4"
  region  = var.dr_region
  network = google_compute_network.dr.id
}

resource "google_compute_external_vpn_gateway" "onprem_frr" {
  name            = "extvpn-onprem-frr"
  redundancy_type = "TWO_IPS_REDUNDANCY"

  interface {
    id         = 0
    ip_address = var.onprem_peer_ip_primary
  }

  interface {
    id         = 1
    ip_address = var.onprem_peer_ip_dr
  }
}

# Baseline 2-tunnel active-active HA VPN (169.254.65.0/30 Primary, 169.254.66.0/30 DR)
resource "google_compute_vpn_tunnel" "primary_t0" {
  name                            = "tun-arena-usc1-t0"
  region                          = var.primary_region
  vpn_gateway                     = google_compute_ha_vpn_gateway.primary.id
  vpn_gateway_interface           = 0
  peer_external_gateway           = google_compute_external_vpn_gateway.onprem_frr.id
  peer_external_gateway_interface = 0
  shared_secret                   = random_password.ha_vpn_shared_secret.result
  router                          = google_compute_router.primary.id
  ike_version                     = 2
}

resource "google_compute_router_interface" "primary_t0" {
  name       = "rif-arena-usc1-t0"
  router     = google_compute_router.primary.name
  region     = var.primary_region
  ip_range   = "169.254.65.1/30"
  vpn_tunnel = google_compute_vpn_tunnel.primary_t0.name
}

resource "google_compute_router_peer" "primary_t0" {
  name                      = "bgp-arena-usc1-t0"
  router                    = google_compute_router.primary.name
  region                    = var.primary_region
  peer_ip_address           = "169.254.65.2"
  peer_asn                  = var.onprem_asn
  advertised_route_priority = 100
  interface                 = google_compute_router_interface.primary_t0.name

  bfd {
    session_initialization_mode = "ACTIVE"
    min_receive_interval        = 300
    min_transmit_interval       = 300
    multiplier                  = 3
  }
}

resource "google_compute_vpn_tunnel" "dr_t0" {
  name                            = "tun-arena-use4-t0"
  region                          = var.dr_region
  vpn_gateway                     = google_compute_ha_vpn_gateway.dr.id
  vpn_gateway_interface           = 0
  peer_external_gateway           = google_compute_external_vpn_gateway.onprem_frr.id
  peer_external_gateway_interface = 1
  shared_secret                   = random_password.ha_vpn_shared_secret.result
  router                          = google_compute_router.dr.id
  ike_version                     = 2
}

resource "google_compute_router_interface" "dr_t0" {
  name       = "rif-arena-use4-t0"
  router     = google_compute_router.dr.name
  region     = var.dr_region
  ip_range   = "169.254.66.1/30"
  vpn_tunnel = google_compute_vpn_tunnel.dr_t0.name
}

resource "google_compute_router_peer" "dr_t0" {
  name                      = "bgp-arena-use4-t0"
  router                    = google_compute_router.dr.name
  region                    = var.dr_region
  peer_ip_address           = "169.254.66.2"
  peer_asn                  = var.onprem_asn
  advertised_route_priority = 110
  interface                 = google_compute_router_interface.dr_t0.name

  bfd {
    session_initialization_mode = "ACTIVE"
    min_receive_interval        = 300
    min_transmit_interval       = 300
    multiplier                  = 3
  }
}

# Optional 4-tunnel full-mesh expansion (169.254.85.0/30 Primary, 169.254.86.0/30 DR)
resource "google_compute_vpn_tunnel" "primary_t1" {
  count                           = var.enable_4_tunnel_full_mesh ? 1 : 0
  name                            = "tun-arena-usc1-t1"
  region                          = var.primary_region
  vpn_gateway                     = google_compute_ha_vpn_gateway.primary.id
  vpn_gateway_interface           = 1
  peer_external_gateway           = google_compute_external_vpn_gateway.onprem_frr.id
  peer_external_gateway_interface = 1
  shared_secret                   = random_password.ha_vpn_shared_secret.result
  router                          = google_compute_router.primary.id
  ike_version                     = 2
}

resource "google_compute_router_interface" "primary_t1" {
  count      = var.enable_4_tunnel_full_mesh ? 1 : 0
  name       = "rif-arena-usc1-t1"
  router     = google_compute_router.primary.name
  region     = var.primary_region
  ip_range   = "169.254.85.1/30"
  vpn_tunnel = google_compute_vpn_tunnel.primary_t1[0].name
}

resource "google_compute_router_peer" "primary_t1" {
  count                     = var.enable_4_tunnel_full_mesh ? 1 : 0
  name                      = "bgp-arena-usc1-t1"
  router                    = google_compute_router.primary.name
  region                    = var.primary_region
  peer_ip_address           = "169.254.85.2"
  peer_asn                  = var.onprem_asn
  advertised_route_priority = 105
  interface                 = google_compute_router_interface.primary_t1[0].name

  bfd {
    session_initialization_mode = "ACTIVE"
    min_receive_interval        = 300
    min_transmit_interval       = 300
    multiplier                  = 3
  }
}

resource "google_compute_vpn_tunnel" "dr_t1" {
  count                           = var.enable_4_tunnel_full_mesh ? 1 : 0
  name                            = "tun-arena-use4-t1"
  region                          = var.dr_region
  vpn_gateway                     = google_compute_ha_vpn_gateway.dr.id
  vpn_gateway_interface           = 1
  peer_external_gateway           = google_compute_external_vpn_gateway.onprem_frr.id
  peer_external_gateway_interface = 0
  shared_secret                   = random_password.ha_vpn_shared_secret.result
  router                          = google_compute_router.dr.id
  ike_version                     = 2
}

resource "google_compute_router_interface" "dr_t1" {
  count      = var.enable_4_tunnel_full_mesh ? 1 : 0
  name       = "rif-arena-use4-t1"
  router     = google_compute_router.dr.name
  region     = var.dr_region
  ip_range   = "169.254.86.1/30"
  vpn_tunnel = google_compute_vpn_tunnel.dr_t1[0].name
}

resource "google_compute_router_peer" "dr_t1" {
  count                     = var.enable_4_tunnel_full_mesh ? 1 : 0
  name                      = "bgp-arena-use4-t1"
  router                    = google_compute_router.dr.name
  region                    = var.dr_region
  peer_ip_address           = "169.254.86.2"
  peer_asn                  = var.onprem_asn
  advertised_route_priority = 115
  interface                 = google_compute_router_interface.dr_t1[0].name

  bfd {
    session_initialization_mode = "ACTIVE"
    min_receive_interval        = 300
    min_transmit_interval       = 300
    multiplier                  = 3
  }
}

resource "google_compute_global_address" "primary_psa_range" {
  name          = "psa-arena-primary-range"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 20
  network       = google_compute_network.primary.id
}

resource "google_service_networking_connection" "primary_psa" {
  network                 = google_compute_network.primary.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.primary_psa_range.name]
}

resource "google_compute_global_address" "dr_psa_range" {
  name          = "psa-arena-dr-range"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 20
  network       = google_compute_network.dr.id
}

resource "google_service_networking_connection" "dr_psa" {
  network                 = google_compute_network.dr.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.dr_psa_range.name]
}
