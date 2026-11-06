locals {
  environment = "production"
}

# 1. Isolated High-Availability VPC Networking in India (asia-south1)
module "networking" {
  source = "../../modules/networking"

  project_id  = var.project_id
  region      = var.region
  environment = local.environment
}

# 2. Least-Privilege IAM & Service Accounts
module "iam" {
  source = "../../modules/iam"

  project_id  = var.project_id
  environment = local.environment
}

# 3. Secret Manager Credentials & Keys
module "secret_manager" {
  source = "../../modules/secret_manager"

  project_id                   = var.project_id
  environment                  = local.environment
  api_service_account_email    = module.iam.api_service_account_email
  worker_service_account_email = module.iam.worker_service_account_email
}

# 4. Storage Buckets with Versioning & Nearline Tiering
module "storage" {
  source = "../../modules/storage"

  project_id                        = var.project_id
  region                            = var.region
  environment                       = local.environment
  scratch_retention_days            = 7
  rendered_nearline_transition_days = 30
}

# 5. Artifact Registry Container Repositories with Immutable Tags
module "artifact_registry" {
  source = "../../modules/artifact_registry"

  project_id  = var.project_id
  region      = var.region
  environment = local.environment
}

# 6. Cloud SQL PostgreSQL 16 (Multi-Zone Regional High Availability)
module "cloud_sql" {
  source = "../../modules/cloud_sql"

  project_id         = var.project_id
  region             = var.region
  environment        = local.environment
  vpc_id             = module.networking.vpc_id
  network_connection = module.networking.network_connection
  database_tier      = "db-custom-4-15360" # 4 vCPU, 15GB RAM
  disk_size_gb       = 50
  db_password        = module.secret_manager.db_password_value
  high_availability  = true # Regional multi-zone failover
}

# 7. Memorystore Redis 7 (Multi-Zone High Availability with Automatic Failover)
module "memorystore" {
  source = "../../modules/memorystore"

  project_id         = var.project_id
  region             = var.region
  environment        = local.environment
  vpc_id             = module.networking.vpc_id
  network_connection = module.networking.network_connection
  redis_tier         = "STANDARD_HA" # Highly available primary + replica
  memory_size_gb     = 5
}

# 8. Cloud Run REST API (Pre-warmed minimum 2 instances, max 20)
module "cloud_run" {
  source = "../../modules/cloud_run"

  project_id               = var.project_id
  region                   = var.region
  environment              = local.environment
  container_image          = var.api_container_image
  service_account_email    = module.iam.api_service_account_email
  connector_id             = module.networking.connector_id
  cpu                      = "2"
  memory                   = "4Gi"
  min_instances            = 2 # Zero cold starts in production
  max_instances            = 20
  db_private_ip            = module.cloud_sql.private_ip_address
  db_password_secret_id    = module.secret_manager.db_password_secret_id
  redis_url                = module.memorystore.redis_url
  uploads_bucket           = module.storage.uploads_bucket_name
  rendered_bucket          = module.storage.rendered_bucket_name
  scratch_bucket           = module.storage.scratch_bucket_name
  gemini_api_key_secret_id = module.secret_manager.gemini_api_key_secret_id
  openai_api_key_secret_id = module.secret_manager.openai_api_key_secret_id
  api_auth_key_secret_id   = module.secret_manager.api_auth_key_secret_id
  allow_unauthenticated    = true
}

# 9. GPU Compute Engine Workers (On-demand instances, min 1, max 10)
module "gpu_workers" {
  source = "../../modules/gpu_workers"

  project_id               = var.project_id
  region                   = var.region
  zone                     = var.zone
  environment              = local.environment
  subnet_id                = module.networking.worker_subnet_id
  service_account_email    = module.iam.worker_service_account_email
  container_image          = var.worker_container_image
  machine_type             = var.machine_type
  gpu_type                 = var.gpu_type
  gpu_count                = 1
  use_spot_instances       = false # Dedicated on-demand VMs for production reliability
  min_replicas             = 1     # Instant responsiveness for production queues
  max_replicas             = 10
  boot_disk_size_gb        = 100
  db_private_ip            = module.cloud_sql.private_ip_address
  db_password_secret_id    = module.secret_manager.db_password_secret_id
  redis_url                = module.memorystore.redis_url
  uploads_bucket           = module.storage.uploads_bucket_name
  rendered_bucket          = module.storage.rendered_bucket_name
  scratch_bucket           = module.storage.scratch_bucket_name
  gemini_api_key_secret_id = module.secret_manager.gemini_api_key_secret_id
  openai_api_key_secret_id = module.secret_manager.openai_api_key_secret_id
}

# 10. Operational Monitoring & Dashboards
module "monitoring" {
  source = "../../modules/monitoring"

  project_id              = var.project_id
  environment             = local.environment
  cloud_run_service_name  = module.cloud_run.service_name
  cloud_sql_instance_name = module.cloud_sql.instance_name
}
