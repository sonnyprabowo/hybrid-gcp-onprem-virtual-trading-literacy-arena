resource "random_id" "onprem_deployment" {
  byte_length = 4
}

locals {
  onprem_labels = {
    app = "virtual-trading-literacy-arena"
    env = var.environment
  }

  baseline_neighbors = [
    {
      name             = "gcp-primary-t0"
      local_apipa_cidr = "169.254.65.2/30"
      peer_ip          = "169.254.65.1"
      remote_as        = var.gcp_asn
      bfd_profile      = "gcp-havpn-300x3"
    },
    {
      name             = "gcp-dr-t0"
      local_apipa_cidr = "169.254.66.2/30"
      peer_ip          = "169.254.66.1"
      remote_as        = var.gcp_asn
      bfd_profile      = "gcp-havpn-300x3"
    },
  ]

  full_mesh_extra_neighbors = var.enable_4_tunnel_full_mesh ? [
    {
      name             = "gcp-primary-t1"
      local_apipa_cidr = "169.254.85.2/30"
      peer_ip          = "169.254.85.1"
      remote_as        = var.gcp_asn
      bfd_profile      = "gcp-havpn-300x3"
    },
    {
      name             = "gcp-dr-t1"
      local_apipa_cidr = "169.254.86.2/30"
      peer_ip          = "169.254.86.1"
      remote_as        = var.gcp_asn
      bfd_profile      = "gcp-havpn-300x3"
    },
  ] : []

  frr_neighbors = concat(local.baseline_neighbors, local.full_mesh_extra_neighbors)

  frr_bfd_bgp_template = <<-EOT
    frr defaults traditional
    hostname frr-arena-onprem-edge
    log syslog informational
    !
    ip prefix-list DENY-DEFAULT seq 5 deny 0.0.0.0/0
    ip prefix-list ALLOW-GCP-SPOKES seq 10 permit 10.74.0.0/16 le 24
    ip prefix-list ALLOW-GCP-SPOKES seq 20 permit 10.75.0.0/16 le 24
    ip prefix-list ALLOW-ONPREM-EXPORT seq 10 permit ${var.diode_subnet_cidr}
    ip prefix-list ALLOW-ONPREM-EXPORT seq 20 permit ${var.pii_vllm_subnet_cidr}
    !
    bfd
     profile gcp-havpn-300x3
      detect-multiplier 3
      receive-interval 300
      transmit-interval 300
     exit
    exit
    !
    router bgp ${var.onprem_asn}
     bgp router-id 10.144.1.1
     no bgp ebgp-requires-policy
     maximum-paths 4
     address-family ipv4 unicast
      network ${var.diode_subnet_cidr}
      network ${var.pii_vllm_subnet_cidr}
     exit-address-family
    exit
  EOT
}

resource "terraform_data" "frr_bgp_bfd_config" {
  input = {
    deployment_id = random_id.onprem_deployment.hex
    labels        = local.onprem_labels
    local_asn     = var.onprem_asn
    remote_asn    = var.gcp_asn
    deny_default  = "0.0.0.0/0"
    bfd_timers_ms = { receive = 300, transmit = 300, multiplier = 3 }
    neighbors     = local.frr_neighbors
    rendered_frr  = local.frr_bfd_bgp_template
  }
}
