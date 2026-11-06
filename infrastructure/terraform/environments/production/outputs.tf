output "api_service_url" {
  description = "The public URL of the deployed Julius REST API in production."
  value       = module.cloud_run.service_url
}

output "artifact_registry_api_repo" {
  description = "Artifact Registry Docker repository URL for production API."
  value       = module.artifact_registry.api_repository_url
}

output "artifact_registry_worker_repo" {
  description = "Artifact Registry Docker repository URL for production Worker."
  value       = module.artifact_registry.worker_repository_url
}

output "cloud_sql_private_ip" {
  description = "The internal VPC IP address of the production PostgreSQL database."
  value       = module.cloud_sql.private_ip_address
}

output "redis_private_ip" {
  description = "The internal VPC IP address of the production Memorystore Redis queue."
  value       = module.memorystore.host
}

output "uploads_bucket" {
  description = "GCS bucket name for client video uploads."
  value       = module.storage.uploads_bucket_name
}

output "rendered_bucket" {
  description = "GCS bucket name for final vertical video clips."
  value       = module.storage.rendered_bucket_name
}

output "monitoring_dashboard_id" {
  description = "Cloud Monitoring dashboard ID for platform telemetry."
  value       = module.monitoring.dashboard_id
}

