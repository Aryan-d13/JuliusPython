output "api_service_account_email" {
  description = "The email address of the Julius API service account."
  value       = google_service_account.api_sa.email
}

output "api_service_account_id" {
  description = "The fully qualified ID of the Julius API service account."
  value       = google_service_account.api_sa.id
}

output "worker_service_account_email" {
  description = "The email address of the Julius GPU worker service account."
  value       = google_service_account.worker_sa.email
}

output "worker_service_account_id" {
  description = "The fully qualified ID of the Julius GPU worker service account."
  value       = google_service_account.worker_sa.id
}

