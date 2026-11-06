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
  default     = "asia-south1-docker.pkg.dev/PROJECT_ID/julius-api-staging/api:latest"
}

variable "worker_container_image" {
  description = "Artifact Registry container image URI for Julius GPU Worker."
  type        = string
  default     = "asia-south1-docker.pkg.dev/PROJECT_ID/julius-worker-staging/worker:latest"
}

variable "use_spot_instances" {
  description = "Whether to use Spot VMs for GPU compute in staging."
  type        = bool
  default     = false
}

variable "gpu_type" {
  description = "NVIDIA accelerator type."
  type        = string
  default     = "nvidia-l4"
}

variable "machine_type" {
  description = "Compute machine type for GPU workers."
  type        = string
  default     = "g2-standard-4"
}

