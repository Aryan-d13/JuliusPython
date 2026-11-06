resource "random_id" "redis_suffix" {
  byte_length = 4
}

resource "google_redis_instance" "cache" {
  name           = "julius-redis-${var.environment}-${random_id.redis_suffix.hex}"
  tier           = var.redis_tier
  memory_size_gb = var.memory_size_gb
  region         = var.region

  # Connect strictly within private VPC via Private Services Access peering
  authorized_network = var.vpc_id
  connect_mode       = "PRIVATE_SERVICE_ACCESS"

  redis_version = "REDIS_7_0"
  display_name  = "Julius Redis Queue & Stream Broker (${var.environment})"

  # Enable Redis AUTH token for access control
  auth_enabled = true

  labels = {
    application = "julius"
    purpose     = "task_queue"
    environment = var.environment
  }

  depends_on = [var.network_connection]
}

