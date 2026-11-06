output "api_service_url" {
  description = "The public URL of the deployed Julius REST API in staging."
  value       = module.cloud_run.service_url
}

output "cloud_sql_private_ip" {
  description = "The internal VPC IP address of the staging PostgreSQL database."
  value       = module.cloud_sql.private_ip_address
}

output "redis_private_ip" {
  description = "The internal VPC IP address of the staging Memorystore Redis queue."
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

