# Compute Engine Instance Template for GPU Workers
resource "google_compute_instance_template" "gpu_worker" {
  name_prefix  = "julius-gpu-template-${var.environment}-"
  machine_type = var.machine_type
  region       = var.region

  description = "Template for Julius Whisper transcription & FFmpeg NVENC GPU workers in ${var.region}."

  # GPU Accelerator configuration
  guest_accelerator {
    type  = var.gpu_type
    count = var.gpu_count
  }

  # Scheduling: Spot/Preemptible toggle and maintenance policy
  scheduling {
    preemptible         = var.use_spot_instances
    provisioning_model  = var.use_spot_instances ? "SPOT" : "STANDARD"
    automatic_restart   = var.use_spot_instances ? false : true
    on_host_maintenance = "TERMINATE" # GPUs require TERMINATE on GCP host maintenance
  }

  # Boot Disk (High-speed NVMe/SSD for OS, Whisper model caches, and local scratch files)
  disk {
    source_image = "cos-cloud/cos-stable" # Container-Optimized OS
    auto_delete  = true
    boot         = true
    disk_type    = "pd-ssd"
    disk_size_gb = var.boot_disk_size_gb
  }

  # Network Interface: Private Subnet Only (NO public IP address assigned)
  network_interface {
    subnetwork = var.subnet_id
    # Omit access_config to ensure zero public IP allocation; egress via Cloud NAT
  }

  # Dedicated Service Account
  service_account {
    email  = var.service_account_email
    scopes = ["cloud-platform"]
  }

  tags = ["julius-gpu-worker"]

  # Startup Script: Configures Container-Optimized OS GPU drivers and runs worker container
  metadata_startup_script = <<-EOF
    #!/bin/bash
    set -euo pipefail
    echo "Starting Julius GPU Worker Bootstrap..."

    # Install GPU drivers on Container-Optimized OS
    cos-extensions install gpu

    # Configure Docker credentials for Google Artifact Registry
    docker-credential-gcr configure-docker --registries="${var.region}-docker.pkg.dev"

    # Run the Julius GPU worker container with all GPUs mounted
    docker run -d \
      --name julius-worker \
      --restart unless-stopped \
      --gpus all \
      --ipc=host \
      -e JULIUS_ENVIRONMENT="${var.environment}" \
      -e JULIUS_REDIS_URL="${var.redis_url}" \
      -e JULIUS_DATABASE_URL="postgresql+asyncpg://julius_app@${var.db_private_ip}:5432/julius" \
      -e JULIUS_STORAGE_BACKEND="gcs" \
      -e JULIUS_STORAGE_UPLOADS_BUCKET="${var.uploads_bucket}" \
      -e JULIUS_STORAGE_RENDERED_BUCKET="${var.rendered_bucket}" \
      -e JULIUS_STORAGE_SCRATCH_BUCKET="${var.scratch_bucket}" \
      -e JULIUS_WHISPER_DEVICE="cuda" \
      -e JULIUS_WHISPER_MODEL="large-v3-turbo" \
      -e JULIUS_HARDWARE_ACCEL="true" \
      "${var.container_image}"

    echo "Julius GPU Worker initialization completed."
  EOF

  labels = {
    application = "julius"
    component   = "gpu_worker"
    environment = var.environment
  }

  lifecycle {
    create_before_destroy = true
  }
}

# Regional Managed Instance Group (MIG)
resource "google_compute_region_instance_group_manager" "gpu_mig" {
  name               = "julius-gpu-mig-${var.environment}"
  base_instance_name = "julius-worker-${var.environment}"
  region             = var.region

  version {
    instance_template = google_compute_instance_template.gpu_worker.id
  }

  target_size = var.min_replicas

  update_policy {
    type                  = "OPPORTUNISTIC"
    minimal_action        = "REPLACE"
    max_surge_fixed       = 1
    max_unavailable_fixed = 0
  }

  named_port {
    name = "health"
    port = 8080
  }
}

# Autoscaler for GPU Worker MIG
resource "google_compute_region_autoscaler" "gpu_autoscaler" {
  name   = "julius-gpu-autoscaler-${var.environment}"
  region = var.region
  target = google_compute_region_instance_group_manager.gpu_mig.id

  autoscaling_policy {
    min_replicas    = var.min_replicas
    max_replicas    = var.max_replicas
    cooldown_period = 180

    cpu_utilization {
      target = var.target_cpu_utilization
    }
  }
}

