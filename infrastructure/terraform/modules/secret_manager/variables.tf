variable "project_id" {
  description = "The GCP project ID."
  type        = string
}

variable "environment" {
  description = "Deployment environment tier (dev, staging, production)."
  type        = string
}

variable "api_service_account_email" {
  description = "Email of the Julius API service account to grant secret access."
  type        = string
}

variable "worker_service_account_email" {
  description = "Email of the Julius Worker service account to grant secret access."
  type        = string
}

