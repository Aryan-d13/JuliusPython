resource "google_cloud_run_v2_service" "api" {
  name     = "julius-api-${var.environment}"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = var.service_account_email

    # Connect to Private Cloud SQL and Memorystore over Serverless VPC Connector
    vpc_access {
      connector = var.connector_id
      egress    = "PRIVATE_RANGES_ONLY"
    }

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }

    containers {
      image = var.container_image

      resources {
        limits = {
          cpu    = var.cpu
          memory = var.memory
        }
        cpu_idle = true
      }

      ports {
        container_port = 8000
      }

      # Standard Configuration Environment Variables
      env {
        name  = "JULIUS_ENVIRONMENT"
        value = var.environment
      }
      env {
        name  = "JULIUS_API_PORT"
        value = "8000"
      }
      env {
        name  = "JULIUS_DATABASE_URL"
        value = "postgresql+asyncpg://julius_app@${var.db_private_ip}:5432/julius"
      }
      env {
        name  = "JULIUS_REDIS_URL"
        value = var.redis_url
      }
      env {
        name  = "JULIUS_STORAGE_BACKEND"
        value = "gcs"
      }
      env {
        name  = "JULIUS_STORAGE_UPLOADS_BUCKET"
        value = var.uploads_bucket
      }
      env {
        name  = "JULIUS_STORAGE_RENDERED_BUCKET"
        value = var.rendered_bucket
      }
      env {
        name  = "JULIUS_STORAGE_SCRATCH_BUCKET"
        value = var.scratch_bucket
      }

      # Secret Manager Injected Environment Variables
      env {
        name = "JULIUS_DB_PASSWORD"
        value_source {
          secret_key_ref {
            secret  = var.db_password_secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "JULIUS_GEMINI_API_KEY"
        value_source {
          secret_key_ref {
            secret  = var.gemini_api_key_secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "JULIUS_OPENAI_API_KEY"
        value_source {
          secret_key_ref {
            secret  = var.openai_api_key_secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "JULIUS_API_AUTH_KEY"
        value_source {
          secret_key_ref {
            secret  = var.api_auth_key_secret_id
            version = "latest"
          }
        }
      }

      # Health checks
      startup_probe {
        http_get {
          path = "/api/v1/health"
          port = 8000
        }
        initial_delay_seconds = 5
        period_seconds        = 10
        failure_threshold     = 5
      }

      liveness_probe {
        http_get {
          path = "/api/v1/health"
          port = 8000
        }
        period_seconds    = 15
        failure_threshold = 3
      }
    }

    labels = {
      application = "julius"
      component   = "api"
      environment = var.environment
    }
  }

  traffic {
    type    = "TRAFFIC_TARGET_ALLOCATION_TYPE_LATEST"
    percent = 100
  }
}

# Allow public invocations if configured (Julius API key middleware guards authenticated routes)
resource "google_cloud_run_v2_service_iam_member" "public_access" {
  count    = var.allow_unauthenticated ? 1 : 0
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.api.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

