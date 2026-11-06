# Dedicated Service Account for Julius Cloud Run REST API
resource "google_service_account" "api_sa" {
  account_id   = "julius-api-${var.environment}"
  display_name = "Julius API Service Account (${var.environment})"
  description  = "Least-privilege identity for Julius FastAPI Cloud Run service."
}

# Dedicated Service Account for Julius GPU Compute Engine Workers
resource "google_service_account" "worker_sa" {
  account_id   = "julius-worker-${var.environment}"
  display_name = "Julius Worker Service Account (${var.environment})"
  description  = "Least-privilege identity for Julius Whisper/NVENC GPU workers."
}

# IAM Role bindings for API Service Account
locals {
  api_roles = [
    "roles/cloudsql.client",
    "roles/secretmanager.secretAccessor",
    "roles/logging.logWriter",
    "roles/monitoring.metricWriter",
    "roles/storage.objectUser",
  ]

  worker_roles = [
    "roles/cloudsql.client",
    "roles/secretmanager.secretAccessor",
    "roles/logging.logWriter",
    "roles/monitoring.metricWriter",
    "roles/artifactregistry.reader",
    "roles/storage.objectAdmin",
  ]
}

resource "google_project_iam_member" "api_roles" {
  for_each = toset(local.api_roles)

  project = var.project_id
  role    = each.key
  member  = "serviceAccount:${google_service_account.api_sa.email}"
}

resource "google_project_iam_member" "worker_roles" {
  for_each = toset(local.worker_roles)

  project = var.project_id
  role    = each.key
  member  = "serviceAccount:${google_service_account.worker_sa.email}"
}

