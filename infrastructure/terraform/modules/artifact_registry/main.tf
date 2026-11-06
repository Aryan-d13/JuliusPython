# Container Registry for Julius API Images
resource "google_artifact_registry_repository" "api_repo" {
  location      = var.region
  repository_id = "julius-api-${var.environment}"
  description   = "Docker container image repository for Julius REST API service."
  format        = "DOCKER"

  docker_config {
    immutable_tags = var.environment == "production" ? true : false
  }

  labels = {
    application = "julius"
    component   = "api"
    environment = var.environment
  }
}

# Container Registry for Julius GPU Worker Images
resource "google_artifact_registry_repository" "worker_repo" {
  location      = var.region
  repository_id = "julius-worker-${var.environment}"
  description   = "Docker container image repository for Julius Whisper/NVENC GPU Worker."
  format        = "DOCKER"

  docker_config {
    immutable_tags = var.environment == "production" ? true : false
  }

  labels = {
    application = "julius"
    component   = "worker"
    environment = var.environment
  }
}

