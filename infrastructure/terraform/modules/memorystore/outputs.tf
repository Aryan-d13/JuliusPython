output "host" {
  description = "The private IP address of the Memorystore Redis instance."
  value       = google_redis_instance.cache.host
}

output "port" {
  description = "The port on which the Redis instance is listening."
  value       = google_redis_instance.cache.port
}

output "auth_string" {
  description = "The auto-generated Redis AUTH string."
  value       = google_redis_instance.cache.auth_string
  sensitive   = true
}

output "redis_url" {
  description = "Formatted Redis connection URL using the private IP and AUTH string."
  value       = "redis://default:${google_redis_instance.cache.auth_string}@${google_redis_instance.cache.host}:${google_redis_instance.cache.port}/0"
  sensitive   = true
}

