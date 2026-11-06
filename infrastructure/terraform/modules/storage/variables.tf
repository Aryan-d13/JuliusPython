variable "project_id" {
  description = "The GCP project ID."
  type        = string
}

variable "region" {
  description = "The primary GCP region for storage buckets."
  type        = string
}

variable "environment" {
  description = "Deployment environment tier (dev, staging, production)."
  type        = string
}

variable "scratch_retention_days" {
  description = "Number of days before temporary scratch files are automatically deleted by GCS lifecycle rules."
  type        = number
  default     = 7
}

variable "rendered_nearline_transition_days" {
  description = "Number of days after which rendered clips transition to Nearline storage class for cost optimization."
  type        = number
  default     = 30
}

