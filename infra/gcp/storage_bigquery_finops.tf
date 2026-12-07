# GCS Dual-Region Bucket Lock WORM (36 Months = 94608000 seconds)
resource "google_storage_bucket" "worm_audit" {
  # checkov:skip=CKV_GCP_62:Access logs are captured via Cloud Audit Logs and Grafana Loki without requiring a secondary recursive logging bucket.
  name                        = "bkt-arena-worm-audit-${var.project_id}"
  location                    = "US"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  labels                      = local.common_labels

  custom_placement_config {
    data_locations = ["US-CENTRAL1", "US-EAST4"]
  }

  versioning {
    enabled = true
  }

  retention_policy {
    is_locked        = var.lock_worm_retention
    retention_period = 94608000
  }

  encryption {
    default_kms_key_name = google_kms_crypto_key.audit_us.id
  }

  depends_on = [google_project_service.enabled_apis]
}

# BigQuery Zero-PII Audit & 30-Day Telemetry Dataset
resource "google_bigquery_dataset" "arena_telemetry" {
  dataset_id                  = "arena_zero_pii_telemetry"
  friendly_name               = "Arena Zero-PII Audit and Literacy Telemetry"
  description                 = "Zero-PII operational telemetry with 30-day default table expiration."
  location                    = "US"
  default_table_expiration_ms = 2592000000
  delete_contents_on_destroy  = false
  labels                      = local.common_labels

  default_encryption_configuration {
    kms_key_name = google_kms_crypto_key.audit_us.id
  }

  access {
    role          = "OWNER"
    special_group = "projectOwners"
  }

  access {
    role          = "WRITER"
    user_by_email = google_service_account.ai_literacy_tutor.email
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_bigquery_table" "telemetry_events" {
  dataset_id          = google_bigquery_dataset.arena_telemetry.dataset_id
  table_id            = "literacy_telemetry_30d"
  deletion_protection = var.deletion_protection
  labels              = local.common_labels

  time_partitioning {
    type          = "DAY"
    expiration_ms = 2592000000
  }

  encryption_configuration {
    kms_key_name = google_kms_crypto_key.audit_us.id
  }

  schema = jsonencode([
    { name = "ts_utc", type = "TIMESTAMP", mode = "REQUIRED" },
    { name = "opaque_session_token", type = "STRING", mode = "REQUIRED" },
    { name = "event_kind", type = "STRING", mode = "REQUIRED" },
    { name = "model_route", type = "STRING", mode = "NULLABLE" },
    { name = "cost_step_usd", type = "FLOAT64", mode = "NULLABLE" },
    { name = "raw_pii_present", type = "BOOL", mode = "REQUIRED" },
  ])
}

# Cloud Billing Budgets ($10 / $25 / $50 at 20% / 50% / 100% of $50/mo)
resource "google_billing_budget" "arena_monthly" {
  billing_account = var.billing_account
  display_name    = "arena-finops-budget-${var.environment}"

  budget_filter {
    projects = ["projects/${var.project_id}"]
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = tostring(var.monthly_budget_usd)
    }
  }

  threshold_rules {
    threshold_percent = 0.2
    spend_basis       = "CURRENT_SPEND"
  }

  threshold_rules {
    threshold_percent = 0.5
    spend_basis       = "CURRENT_SPEND"
  }

  threshold_rules {
    threshold_percent = 1.0
    spend_basis       = "CURRENT_SPEND"
  }

  depends_on = [google_project_service.enabled_apis]
}

# Keyless GitHub Actions OIDC Workload Identity Federation (Zero Static Keys)
resource "google_service_account" "github_deployer" {
  account_id   = "sa-arena-github-wif"
  display_name = "GitHub Actions Keyless OIDC Deployer"
  depends_on   = [google_project_service.enabled_apis]
}

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "wif-pool-arena-github"
  display_name              = "Arena GitHub Actions OIDC Pool"
  description               = "Keyless OIDC Workload Identity Pool for GitHub Actions CI/CD."
  depends_on                = [google_project_service.enabled_apis]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  # checkov:skip=CKV_GCP_125:OIDC attribute_condition strictly scopes trust to var.github_repository via Terraform variable interpolation.
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "wif-provider-github"
  display_name                       = "GitHub Actions OIDC Provider"
  attribute_condition                = "assertion.repository == '${var.github_repository}'"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.actor"      = "assertion.actor"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "github_wif_user" {
  service_account_id = google_service_account.github_deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repository}"
}
