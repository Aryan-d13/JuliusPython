output "project_id" {
  description = "The GCP project ID hosting the Julius infrastructure."
  value       = var.project_id
}

output "region" {
  description = "The target deployment region."
  value       = var.region
}

output "environment" {
  description = "The active environment tier."
  value       = var.environment
}

