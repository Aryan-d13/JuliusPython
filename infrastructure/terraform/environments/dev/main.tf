locals {
  environment = "dev"
}

# 1. Isolated VPC Networking in India (asia-south1)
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

# 4. Storage Buckets (Uploads, Scratch, Rendered)
module "storage" {
  source = "../../modules/storage"

  project_id             = var.project_id
  region                 = var.region
  environment            = local.environment
  scratch_retention_days = 3 # 3-day aggressive cleanup in dev
}

# 5. Artifact Registry Container Repositories
module "artifact_registry" {
  source = "../../modules/artifact_registry"

  project_id  = var.project_id
  region      = var.region
  environment = local.environment
}

# 6. Cloud SQL PostgreSQL 16 (Private IP only, cost-optimized for dev)
module "cloud_sql" {
  source = "../../modules/cloud_sql"

  project_id         = var.project_id
  region             = var.region
  environment        = local.environment
  vpc_id             = module.networking.vpc_id
  network_connection = module.networking.network_connection
  database_tier      = "db-custom-1-3840"
  disk_size_gb       = 10
  db_password        = module.secret_manager.db_password_value
  high_availability  = false
}

# 7. Memorystore Redis 7 (Private IP only, single node for dev)
module "memorystore" {
  source = "../../modules/memorystore"

  project_id         = var.project_id
  region             = var.region
  environment        = local.environment
  vpc_id             = module.networking.vpc_id
  network_connection = module.networking.network_connection
  redis_tier         = "BASIC"
  memory_size_gb     = 1
}

# 8. Cloud Run REST API (Scales to 0 when idle to eliminate compute cost)
module "cloud_run" {
  source = "../../modules/cloud_run"

  project_id               = var.project_id
  region                   = var.region
  environment              = local.environment
  container_image          = var.api_container_image
  service_account_email    = module.iam.api_service_account_email
  connector_id             = module.networking.connector_id
  cpu                      = "1"
  memory                   = "2Gi"
  min_instances            = 0 # Scale to zero when idle
  max_instances            = 3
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

# 9. GPU Compute Engine Workers (Scales to 0, Spot GPU instances for dev savings)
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
  use_spot_instances       = var.use_spot_instances
  min_replicas             = 0 # Zero idle GPU cost when queue is empty
  max_replicas             = 2
  boot_disk_size_gb        = 60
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
