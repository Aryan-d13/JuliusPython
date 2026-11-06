output "instance_name" {
  description = "The name of the Cloud SQL instance."
  value       = google_sql_database_instance.postgres.name
}

output "instance_connection_name" {
  description = "The connection name of the Cloud SQL instance (project:region:instance)."
  value       = google_sql_database_instance.postgres.connection_name
}

output "private_ip_address" {
  description = "The private IPv4 address of the Cloud SQL PostgreSQL instance."
  value       = google_sql_database_instance.postgres.private_ip_address
}

output "database_name" {
  description = "The application database name."
  value       = google_sql_database.julius_db.name
}

output "database_user" {
  description = "The application database username."
  value       = google_sql_user.julius_user.name
}

