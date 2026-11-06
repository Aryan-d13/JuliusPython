output "service_name" {
  description = "The name of the Cloud Run API service."
  value       = google_cloud_run_v2_service.api.name
}

output "service_url" {
  description = "The publicly reachable URL of the deployed Julius REST API."
  value       = google_cloud_run_v2_service.api.uri
}

output "service_id" {
  description = "The fully qualified Cloud Run service ID."
  value       = google_cloud_run_v2_service.api.id
}

