variable "project_id" {
  description = "The GCP project ID to host the Julius resources."
  type        = string
}

variable "region" {
  description = "The primary GCP region for regional resources (default: asia-south1 / Mumbai, India)."
  type        = string
  default     = "asia-south1"
}

variable "zone" {
  description = "The default GCP zone within the India region for zonal resources (e.g. asia-south1-a)."
  type        = string
  default     = "asia-south1-a"
}

variable "environment" {
  description = "The deployment environment tier: dev, staging, or production."
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "The environment must be one of: dev, staging, production."
  }
}
