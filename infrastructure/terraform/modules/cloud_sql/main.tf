resource "random_id" "db_name_suffix" {
  byte_length = 4
}

resource "google_sql_database_instance" "postgres" {
  name             = "julius-db-${var.environment}-${random_id.db_name_suffix.hex}"
  database_version = "POSTGRES_16"
  region           = var.region

  # Prevent accidental destruction of stateful database
  deletion_protection = var.environment == "production" ? true : false

  settings {
    tier              = var.database_tier
    availability_type = var.high_availability ? "REGIONAL" : "ZONAL"
    disk_size         = var.disk_size_gb
    disk_type         = "PD_SSD"
    disk_autoresize   = true

    # Zero public internet exposure: strict private IP within VPC
    ip_configuration {
      ipv4_enabled                                  = false
      private_network                               = var.vpc_id
      enable_private_path_for_google_cloud_services = true
      ssl_mode                                      = "ENCRYPTED_ONLY"
    }

    backup_configuration {
      enabled                        = true
      start_time                     = "02:00" # 07:30 IST
      location                       = var.region
      point_in_time_recovery_enabled = var.high_availability
      transaction_log_retention_days = var.high_availability ? 7 : 3
    }

    database_flags {
      name  = "max_connections"
      value = "100"
    }

    database_flags {
      name  = "log_connections"
      value = "on"
    }

    database_flags {
      name  = "log_disconnections"
      value = "on"
    }

    user_labels = {
      application = "julius"
      environment = var.environment
    }
  }

  depends_on = [var.network_connection]
}

# Application database
resource "google_sql_database" "julius_db" {
  name     = "julius"
  instance = google_sql_database_instance.postgres.name
}

# Application database user
resource "google_sql_user" "julius_user" {
  name     = "julius_app"
  instance = google_sql_database_instance.postgres.name
  password = var.db_password
}
