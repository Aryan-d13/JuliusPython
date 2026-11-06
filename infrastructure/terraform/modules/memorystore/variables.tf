variable "project_id" {
  description = "The GCP project ID."
  type        = string
}

variable "region" {
  description = "The GCP region for the Redis instance (e.g. asia-south1)."
  type        = string
}

variable "environment" {
  description = "Deployment environment tier (dev, staging, production)."
  type        = string
}

variable "vpc_id" {
  description = "The VPC network ID to attach Memorystore Redis to."
  type        = string
}

variable "network_connection" {
  description = "Dependency reference to ensure Private Services Access peering is established."
  type        = any
}

variable "redis_tier" {
  description = "Service tier: BASIC (single node) or STANDARD_HA (high-availability with replica failover)."
  type        = string
  default     = "BASIC"
}

variable "memory_size_gb" {
  description = "Redis memory capacity in GiB."
  type        = number
  default     = 1
}

