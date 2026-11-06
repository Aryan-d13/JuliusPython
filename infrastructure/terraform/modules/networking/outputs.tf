output "vpc_id" {
  description = "The ID of the custom Julius VPC network."
  value       = google_compute_network.vpc.id
}

output "vpc_name" {
  description = "The name of the custom Julius VPC network."
  value       = google_compute_network.vpc.name
}

output "worker_subnet_id" {
  description = "The ID of the private GPU worker subnet."
  value       = google_compute_subnetwork.worker_subnet.id
}

output "worker_subnet_name" {
  description = "The name of the private GPU worker subnet."
  value       = google_compute_subnetwork.worker_subnet.name
}

output "connector_id" {
  description = "The ID of the Serverless VPC Access connector for Cloud Run."
  value       = google_vpc_access_connector.connector.id
}

output "network_connection" {
  description = "The Private Services Access peering connection (dependency for Cloud SQL and Memorystore)."
  value       = google_service_networking_connection.private_vpc_connection.id
}

