output "api_repository_id" {
  description = "The repository ID for the API container images."
  value       = google_artifact_registry_repository.api_repo.repository_id
}

output "api_repository_url" {
  description = "The full registry URL prefix for the API container images."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.api_repo.repository_id}"
}

output "worker_repository_id" {
  description = "The repository ID for the Worker container images."
  value       = google_artifact_registry_repository.worker_repo.repository_id
}

output "worker_repository_url" {
  description = "The full registry URL prefix for the Worker container images."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.worker_repo.repository_id}"
}

