variable "project_id" {
  description = "The GCP project ID."
  type        = string
}

variable "region" {
  description = "The GCP region for the Cloud SQL instance."
  type        = string
}

variable "environment" {
  description = "Deployment environment tier (dev, staging, production)."
  type        = string
}

variable "vpc_id" {
  description = "The VPC network ID to attach the private IP Cloud SQL instance to."
  type        = string
}

variable "network_connection" {
  description = "Dependency reference to ensure Private Services Access peering is established before Cloud SQL creation."
  type        = any
}

variable "database_tier" {
  description = "The machine tier for Cloud SQL (e.g. db-f1-micro for dev, db-custom-2-7680 for prod)."
  type        = string
  default     = "db-custom-2-7680"
}

variable "disk_size_gb" {
  description = "Storage disk size in GB."
  type        = number
  default     = 20
}

variable "db_password" {
  description = "Master password for the application database user."
  type        = string
  sensitive   = true
}

variable "high_availability" {
  description = "Whether to deploy Cloud SQL across multiple zones (REGIONAL vs ZONAL)."
  type        = bool
  default     = false
}

