# Random generator for database password (avoids hardcoding secrets)
resource "random_password" "db_password" {
  length           = 32
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>:?"
}

# Secret: PostgreSQL Database Master Password
resource "google_secret_manager_secret" "db_password" {
  secret_id = "julius-db-password-${var.environment}"

  replication {
    auto {}
  }

  labels = {
    application = "julius"
    environment = var.environment
  }
}

resource "google_secret_manager_secret_version" "db_password" {
  secret      = google_secret_manager_secret.db_password.id
  secret_data = random_password.db_password.result
}

# Secret: Google Gemini API Key
resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = "julius-gemini-api-key-${var.environment}"

  replication {
    auto {}
  }

  labels = {
    application = "julius"
    environment = var.environment
  }
}

# Secret: OpenAI API Key (Optional fallback)
resource "google_secret_manager_secret" "openai_api_key" {
  secret_id = "julius-openai-api-key-${var.environment}"

  replication {
    auto {}
  }

  labels = {
    application = "julius"
    environment = var.environment
  }
}

# Secret: Internal API Authentication Key
resource "google_secret_manager_secret" "api_auth_key" {
  secret_id = "julius-api-auth-key-${var.environment}"

  replication {
    auto {}
  }

  labels = {
    application = "julius"
    environment = var.environment
  }
}

# IAM bindings for Secret Access to API Service Account
locals {
  managed_secrets = [
    google_secret_manager_secret.db_password.secret_id,
    google_secret_manager_secret.gemini_api_key.secret_id,
    google_secret_manager_secret.openai_api_key.secret_id,
    google_secret_manager_secret.api_auth_key.secret_id,
  ]
}

resource "google_secret_manager_secret_iam_member" "api_access" {
  for_each  = toset(local.managed_secrets)
  secret_id = each.key
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${var.api_service_account_email}"
}

resource "google_secret_manager_secret_iam_member" "worker_access" {
  for_each  = toset(local.managed_secrets)
  secret_id = each.key
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${var.worker_service_account_email}"
}

