variable "project_id" {
  description = "The GCP project ID for production."
  type        = string
}

variable "region" {
  description = "The GCP region for production (default: asia-south1 / Mumbai, India)."
  type        = string
  default     = "asia-south1"
}

variable "zone" {
  description = "The default GCP zone within the India region."
  type        = string
  default     = "asia-south1-a"
}

variable "api_container_image" {
  description = "Artifact Registry container image URI for production Julius API."
  type        = string
}

variable "worker_container_image" {
  description = "Artifact Registry container image URI for production Julius GPU Worker."
  type        = string
}

variable "gpu_type" {
  description = "NVIDIA accelerator type."
  type        = string
  default     = "nvidia-l4"
}

variable "machine_type" {
  description = "Compute machine type for GPU workers in production."
  type        = string
  default     = "g2-standard-8"
}

