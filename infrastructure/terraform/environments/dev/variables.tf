variable "project_id" {
  description = "The GCP project ID."
  type        = string
}

variable "region" {
  description = "The GCP region (default: asia-south1 / Mumbai, India)."
  type        = string
  default     = "asia-south1"
}

variable "zone" {
  description = "The GCP zone (default: asia-south1-a)."
  type        = string
  default     = "asia-south1-a"
}

variable "api_container_image" {
  description = "Artifact Registry container image URI for Julius API."
  type        = string
  default     = "asia-south1-docker.pkg.dev/PROJECT_ID/julius-api-dev/api:latest"
}

variable "worker_container_image" {
  description = "Artifact Registry container image URI for Julius GPU Worker."
  type        = string
  default     = "asia-south1-docker.pkg.dev/PROJECT_ID/julius-worker-dev/worker:latest"
}

variable "use_spot_instances" {
  description = "Whether to use Spot VMs for GPU compute (saves 60-70% in dev)."
  type        = bool
  default     = true
}

variable "gpu_type" {
  description = "NVIDIA accelerator type (e.g. nvidia-l4 or nvidia-tesla-t4)."
  type        = string
  default     = "nvidia-l4"
}

variable "machine_type" {
  description = "Compute machine type for GPU workers (e.g. g2-standard-4 or n1-standard-4)."
  type        = string
  default     = "g2-standard-4"
}

