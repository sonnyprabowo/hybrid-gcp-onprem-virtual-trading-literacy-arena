# Private GCP PSC Endpoints (Atlas 10.74/75.240.10, Confluent 10.74/75.240.20)
resource "google_compute_address" "psc_atlas_primary" {
  name         = "psc-ip-atlas-usc1"
  region       = var.primary_region
  subnetwork   = google_compute_subnetwork.primary_psc.id
  address_type = "INTERNAL"
  address      = "10.74.240.10"
}

resource "google_compute_forwarding_rule" "psc_atlas_primary" {
  name                    = "psc-fr-atlas-usc1"
  region                  = var.primary_region
  network                 = google_compute_network.primary.id
  ip_address              = google_compute_address.psc_atlas_primary.id
  load_balancing_scheme   = ""
  target                  = var.atlas_service_attachment_primary
  allow_psc_global_access = true
}

resource "google_compute_address" "psc_atlas_dr" {
  name         = "psc-ip-atlas-use4"
  region       = var.dr_region
  subnetwork   = google_compute_subnetwork.dr_psc.id
  address_type = "INTERNAL"
  address      = "10.75.240.10"
}

resource "google_compute_forwarding_rule" "psc_atlas_dr" {
  name                    = "psc-fr-atlas-use4"
  region                  = var.dr_region
  network                 = google_compute_network.dr.id
  ip_address              = google_compute_address.psc_atlas_dr.id
  load_balancing_scheme   = ""
  target                  = var.atlas_service_attachment_dr
  allow_psc_global_access = true
}

resource "google_compute_address" "psc_confluent_primary" {
  name         = "psc-ip-confluent-usc1"
  region       = var.primary_region
  subnetwork   = google_compute_subnetwork.primary_psc.id
  address_type = "INTERNAL"
  address      = "10.74.240.20"
}

resource "google_compute_forwarding_rule" "psc_confluent_primary" {
  name                    = "psc-fr-confluent-usc1"
  region                  = var.primary_region
  network                 = google_compute_network.primary.id
  ip_address              = google_compute_address.psc_confluent_primary.id
  load_balancing_scheme   = ""
  target                  = var.confluent_service_attachment_primary
  allow_psc_global_access = true
}

resource "google_compute_address" "psc_confluent_dr" {
  name         = "psc-ip-confluent-use4"
  region       = var.dr_region
  subnetwork   = google_compute_subnetwork.dr_psc.id
  address_type = "INTERNAL"
  address      = "10.75.240.20"
}

resource "google_compute_forwarding_rule" "psc_confluent_dr" {
  name                    = "psc-fr-confluent-use4"
  region                  = var.dr_region
  network                 = google_compute_network.dr.id
  ip_address              = google_compute_address.psc_confluent_dr.id
  load_balancing_scheme   = ""
  target                  = var.confluent_service_attachment_dr
  allow_psc_global_access = true
}

# Split-Horizon Cloud DNS (Public RFC 2606 + Private Internal Resolution)
resource "google_dns_managed_zone" "public" {
  name        = "dns-arena-public"
  dns_name    = "example.com."
  description = "Public split-horizon DNS zone for arena.example.com and academy.example.com."
  visibility  = "public"
  labels      = local.common_labels

  dnssec_config {
    state = "on"
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_dns_record_set" "arena_public" {
  name         = "arena.example.com."
  managed_zone = google_dns_managed_zone.public.name
  type         = "A"
  ttl          = 300
  rrdatas      = [var.edge_public_ip_doc]
}

resource "google_dns_record_set" "academy_public" {
  name         = "academy.example.com."
  managed_zone = google_dns_managed_zone.public.name
  type         = "A"
  ttl          = 300
  rrdatas      = [var.edge_public_ip_doc]
}

resource "google_dns_managed_zone" "private" {
  name        = "dns-arena-private"
  dns_name    = "example.internal."
  description = "Private split-horizon DNS zone for internal PSC endpoints and sovereign on-prem vLLM."
  visibility  = "private"
  labels      = local.common_labels

  private_visibility_config {
    networks {
      network_url = google_compute_network.primary.id
    }
    networks {
      network_url = google_compute_network.dr.id
    }
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_dns_record_set" "arena_internal" {
  name         = "arena.example.internal."
  managed_zone = google_dns_managed_zone.private.name
  type         = "A"
  ttl          = 60
  rrdatas      = [google_compute_address.psc_atlas_primary.address]
}

resource "google_dns_record_set" "llm_internal" {
  name         = "llm.example.internal."
  managed_zone = google_dns_managed_zone.private.name
  type         = "A"
  ttl          = 60
  rrdatas      = [var.onprem_vllm_ip]
}

resource "google_dns_record_set" "kafka_internal" {
  name         = "kafka.arena.example.internal."
  managed_zone = google_dns_managed_zone.private.name
  type         = "A"
  ttl          = 60
  rrdatas      = [google_compute_address.psc_confluent_primary.address]
}
