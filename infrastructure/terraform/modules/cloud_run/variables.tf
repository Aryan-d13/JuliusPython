variable "project_id" {
  description = "The GCP project ID."
  type        = string
}

variable "region" {
  description = "The GCP region for Cloud Run (e.g. asia-south1)."
  type        = string
}

variable "environment" {
  description = "Deployment environment tier (dev, staging, production)."
  type        = string
}

variable "container_image" {
  description = "The fully qualified Artifact Registry container image URI for Julius API."
  type        = string
}

variable "service_account_email" {
  description = "Email of the dedicated Julius API service account."
  type        = string
}

variable "connector_id" {
  description = "The Serverless VPC Access connector ID for private VPC connectivity."
  type        = string
}

variable "cpu" {
  description = "CPU allocated per Cloud Run instance (e.g. 1, 2, 4)."
  type        = string
  default     = "2"
}

variable "memory" {
  description = "Memory allocated per Cloud Run instance (e.g. 2Gi, 4Gi)."
  type        = string
  default     = "4Gi"
}

variable "min_instances" {
  description = "Minimum running instances (0 allows scaling to zero in dev to save costs)."
  type        = number
  default     = 0
}

variable "max_instances" {
  description = "Maximum instances for auto-scaling under peak traffic."
  type        = number
  default     = 10
}

variable "db_private_ip" {
  description = "Private IP address of the Cloud SQL PostgreSQL instance."
  type        = string
}

variable "db_password_secret_id" {
  description = "Secret Manager secret ID for database password."
  type        = string
}

variable "redis_url" {
  description = "Private Redis connection string."
  type        = string
  sensitive   = true
}

variable "uploads_bucket" {
  description = "Name of the GCS uploads bucket."
  type        = string
}

variable "rendered_bucket" {
  description = "Name of the GCS rendered clips bucket."
  type        = string
}

variable "scratch_bucket" {
  description = "Name of the GCS scratch bucket."
  type        = string
}

variable "gemini_api_key_secret_id" {
  description = "Secret Manager secret ID for Gemini API key."
  type        = string
}

variable "openai_api_key_secret_id" {
  description = "Secret Manager secret ID for OpenAI API key."
  type        = string
}

variable "api_auth_key_secret_id" {
  description = "Secret Manager secret ID for internal REST API key authentication."
  type        = string
}

variable "allow_unauthenticated" {
  description = "Whether to allow public access to the Cloud Run API (protected by Julius API Key auth)."
  type        = bool
  default     = true
}

