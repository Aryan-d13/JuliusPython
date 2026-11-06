variable "project_id" {
  description = "The GCP project ID."
  type        = string
}

variable "environment" {
  description = "Deployment environment tier (dev, staging, production)."
  type        = string
}

variable "cloud_run_service_name" {
  description = "Name of the Cloud Run API service to monitor."
  type        = string
}

variable "cloud_sql_instance_name" {
  description = "Name of the Cloud SQL PostgreSQL instance to monitor."
  type        = string
}

