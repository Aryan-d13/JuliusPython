variable "project_id" {
  description = "The GCP project ID."
  type        = string
}

variable "region" {
  description = "The GCP region."
  type        = string
}

variable "environment" {
  description = "Deployment environment tier (dev, staging, production)."
  type        = string
}

variable "vpc_name" {
  description = "Name of the custom VPC network."
  type        = string
  default     = "julius-vpc"
}

variable "worker_subnet_cidr" {
  description = "CIDR block for the GPU workers subnet."
  type        = string
  default     = "10.10.0.0/20"
}

variable "connector_subnet_cidr" {
  description = "CIDR block for the Serverless VPC Access connector (/28 required)."
  type        = string
  default     = "10.10.16.0/28"
}

