# Dedicated Workload Identity Service Account for Cloud Run ai-literacy-tutor
resource "google_service_account" "ai_literacy_tutor" {
  account_id   = "sa-ai-literacy-tutor"
  display_name = "AI Literacy Tutor Cloud Run Workload Identity"
  depends_on   = [google_project_service.enabled_apis]
}

resource "google_project_iam_member" "tutor_vertex_ai" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.ai_literacy_tutor.email}"
}

resource "google_project_iam_member" "tutor_model_armor" {
  project = var.project_id
  role    = "roles/modelarmor.user"
  member  = "serviceAccount:${google_service_account.ai_literacy_tutor.email}"
}

resource "google_project_iam_member" "tutor_audit_writer" {
  project = var.project_id
  role    = "roles/storage.objectCreator"
  member  = "serviceAccount:${google_service_account.ai_literacy_tutor.email}"
}

# Dual-Region Cloud Run v2 ai-literacy-tutor with Direct VPC Egress (.48.0/24)
resource "google_cloud_run_v2_service" "ai_literacy_tutor_primary" {
  name                = "ai-literacy-tutor"
  location            = var.primary_region
  ingress             = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
  deletion_protection = var.deletion_protection
  labels              = local.common_labels

  template {
    service_account = google_service_account.ai_literacy_tutor.email
    encryption_key  = google_kms_crypto_key.primary.id

    scaling {
      min_instance_count = 1
      max_instance_count = 20
    }

    vpc_access {
      egress = "PRIVATE_RANGES_ONLY"

      network_interfaces {
        network    = google_compute_network.primary.name
        subnetwork = google_compute_subnetwork.primary_direct_vpc.name
      }
    }

    containers {
      image = var.tutor_container_image

      ports {
        container_port = 8080
      }

      env {
        name  = "VERTEX_AI_REGION"
        value = var.primary_region
      }

      env {
        name  = "MODEL_ARMOR_TEMPLATE"
        value = var.model_armor_template_id
      }

      env {
        name  = "ONPREM_VLLM_ENDPOINT"
        value = "http://${var.onprem_vllm_ip}:8000/v1"
      }

      env {
        name  = "AI_TUTOR_VPC_EGRESS_SUBNET"
        value = google_compute_subnetwork.primary_direct_vpc.ip_cidr_range
      }
    }
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_cloud_run_v2_service" "ai_literacy_tutor_dr" {
  name                = "ai-literacy-tutor-dr"
  location            = var.dr_region
  ingress             = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
  deletion_protection = var.deletion_protection
  labels              = local.common_labels

  template {
    service_account = google_service_account.ai_literacy_tutor.email
    encryption_key  = google_kms_crypto_key.dr.id

    scaling {
      min_instance_count = 1
      max_instance_count = 20
    }

    vpc_access {
      egress = "PRIVATE_RANGES_ONLY"

      network_interfaces {
        network    = google_compute_network.dr.name
        subnetwork = google_compute_subnetwork.dr_direct_vpc.name
      }
    }

    containers {
      image = var.tutor_container_image

      ports {
        container_port = 8080
      }

      env {
        name  = "VERTEX_AI_REGION"
        value = var.dr_region
      }

      env {
        name  = "MODEL_ARMOR_TEMPLATE"
        value = var.model_armor_template_id
      }

      env {
        name  = "ONPREM_VLLM_ENDPOINT"
        value = "http://${var.onprem_vllm_ip}:8000/v1"
      }

      env {
        name  = "AI_TUTOR_VPC_EGRESS_SUBNET"
        value = google_compute_subnetwork.dr_direct_vpc.ip_cidr_range
      }
    }
  }

  depends_on = [google_project_service.enabled_apis]
}
