variable "project_id" {
  description = "The GCP project ID."
  type        = string
}

variable "region" {
  description = "The primary GCP region for GPU workers (default: asia-south1 / Mumbai, India)."
  type        = string
  default     = "asia-south1"
}

variable "zone" {
  description = "The GCP zone for GPU worker placement (e.g. asia-south1-a)."
  type        = string
  default     = "asia-south1-a"
}

variable "environment" {
  description = "Deployment environment tier (dev, staging, production)."
  type        = string
}

variable "subnet_id" {
  description = "The ID of the private worker subnet."
  type        = string
}

variable "service_account_email" {
  description = "Email of the dedicated Julius GPU Worker service account."
  type        = string
}

variable "container_image" {
  description = "Artifact Registry container image URI for Julius GPU Worker."
  type        = string
}

variable "machine_type" {
  description = "Compute Engine machine type (e.g. g2-standard-4 for NVIDIA L4, or n1-standard-4 for NVIDIA T4)."
  type        = string
  default     = "g2-standard-4"
}

variable "gpu_type" {
  description = "NVIDIA accelerator type: nvidia-l4 or nvidia-tesla-t4."
  type        = string
  default     = "nvidia-l4"
}

variable "gpu_count" {
  description = "Number of GPUs attached per worker instance."
  type        = number
  default     = 1
}

variable "use_spot_instances" {
  description = "Whether to use Spot (preemptible) VMs for 60-70% cost savings on GPU compute."
  type        = bool
  default     = true
}

variable "min_replicas" {
  description = "Minimum running GPU worker instances (set 0 to avoid idle GPU costs when queue is empty)."
  type        = number
  default     = 0
}

variable "max_replicas" {
  description = "Maximum running GPU worker instances during peak load."
  type        = number
  default     = 3
}

variable "target_cpu_utilization" {
  description = "Target CPU utilization fraction (0.1 - 1.0) to trigger auto-scaling."
  type        = number
  default     = 0.75
}

variable "boot_disk_size_gb" {
  description = "Boot disk size in GB (provides high-speed scratch storage for model weights and media)."
  type        = number
  default     = 100
}

variable "db_private_ip" {
  description = "Private IP address of the Cloud SQL PostgreSQL instance."
  type        = string
}

variable "db_password_secret_id" {
  description = "Secret Manager secret ID for database master password."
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

