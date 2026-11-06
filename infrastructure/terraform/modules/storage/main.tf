# Random string suffix for global GCS bucket name uniqueness
resource "random_id" "bucket_suffix" {
  byte_length = 4
}

# 1. Uploads Bucket: Raw long-form video uploads from clients
resource "google_storage_bucket" "uploads" {
  name                        = "julius-uploads-${var.environment}-${random_id.bucket_suffix.hex}"
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = false
  }

  cors {
    origin          = ["*"]
    method          = ["GET", "PUT", "POST", "HEAD"]
    response_header = ["*"]
    max_age_seconds = 3600
  }

  lifecycle_rule {
    action {
      type = "Delete"
    }
    condition {
      age = 14 # Clean up raw uploads after 14 days
    }
  }

  labels = {
    application = "julius"
    purpose     = "uploads"
    environment = var.environment
  }
}

# 2. Scratch Bucket: Intermediate normalized audio WAVs, chunks, temporary frames
resource "google_storage_bucket" "scratch" {
  name                        = "julius-scratch-${var.environment}-${random_id.bucket_suffix.hex}"
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = false
  }

  lifecycle_rule {
    action {
      type = "Delete"
    }
    condition {
      age = var.scratch_retention_days
    }
  }

  labels = {
    application = "julius"
    purpose     = "scratch"
    environment = var.environment
  }
}

# 3. Rendered Bucket: High-retention short-form vertical clips and ASS subtitles
resource "google_storage_bucket" "rendered" {
  name                        = "julius-rendered-${var.environment}-${random_id.bucket_suffix.hex}"
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = true
  }

  cors {
    origin          = ["*"]
    method          = ["GET", "HEAD"]
    response_header = ["*"]
    max_age_seconds = 3600
  }

  # Cost Optimization: Transition older clips to Nearline storage
  lifecycle_rule {
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
    condition {
      age = var.rendered_nearline_transition_days
    }
  }

  labels = {
    application = "julius"
    purpose     = "rendered"
    environment = var.environment
  }
}

