provider "google" {
  project = var.project_id
  region  = var.region
  zone    = var.zone

  default_labels = {
    application = "julius"
    managed_by  = "terraform"
    environment = var.environment
  }
}

provider "google-beta" {
  project = var.project_id
  region  = var.region
  zone    = var.zone

  default_labels = {
    application = "julius"
    managed_by  = "terraform"
    environment = var.environment
  }
}

