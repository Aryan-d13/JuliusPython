resource "google_compute_network" "vpc" {
  name                    = "${var.vpc_name}-${var.environment}"
  auto_create_subnetworks = false
  routing_mode            = "REGIONAL"
  description             = "Custom isolated VPC for Julius ${var.environment} workload."
}

# Subnet for GPU Compute Engine Workers
resource "google_compute_subnetwork" "worker_subnet" {
  name                     = "julius-worker-subnet-${var.environment}"
  ip_cidr_range            = var.worker_subnet_cidr
  region                   = var.region
  network                  = google_compute_network.vpc.id
  private_ip_google_access = true
  description              = "Private subnet for Julius Whisper/NVENC GPU workers."
}

# Subnet for Serverless VPC Access Connector (Cloud Run egress)
resource "google_compute_subnetwork" "connector_subnet" {
  name          = "julius-connector-subnet-${var.environment}"
  ip_cidr_range = var.connector_subnet_cidr
  region        = var.region
  network       = google_compute_network.vpc.id
  description   = "Dedicated /28 subnet for Cloud Run Serverless VPC Connector."
}

# Serverless VPC Access Connector for Cloud Run to reach Private IP Cloud SQL & Redis
resource "google_vpc_access_connector" "connector" {
  name          = "julius-vpc-conn-${var.environment}"
  region        = var.region
  min_instances = 2
  max_instances = var.environment == "production" ? 10 : 3
  machine_type  = "e2-micro"

  subnet {
    name = google_compute_subnetwork.connector_subnet.name
  }
}

# Reserved IP block for Private Services Access (Cloud SQL and Memorystore Redis)
resource "google_compute_global_address" "private_ip_alloc" {
  name          = "julius-psa-range-${var.environment}"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = google_compute_network.vpc.id
  description   = "Reserved internal IP block for Cloud SQL and Memorystore Redis peering."
}

# Establish Private Services Peering Connection with Google Service Networking
resource "google_service_networking_connection" "private_vpc_connection" {
  network                 = google_compute_network.vpc.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_ip_alloc.name]
}

# Cloud Router for outbound NAT (enables private GPU workers to pull models & updates)
resource "google_compute_router" "router" {
  name    = "julius-router-${var.environment}"
  region  = var.region
  network = google_compute_network.vpc.id
}

# Cloud NAT for outbound internet connectivity from private subnets
resource "google_compute_router_nat" "nat" {
  name                               = "julius-nat-${var.environment}"
  router                             = google_compute_router.router.name
  region                             = var.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"

  log_config {
    enable = true
    filter = "ERRORS_ONLY"
  }
}

# Firewall: Allow internal communication across subnets
resource "google_compute_firewall" "allow_internal" {
  name        = "julius-allow-internal-${var.environment}"
  network     = google_compute_network.vpc.id
  description = "Allows communication between internal subnets in the VPC."

  allow {
    protocol = "tcp"
    ports    = ["0-65535"]
  }
  allow {
    protocol = "udp"
    ports    = ["0-65535"]
  }
  allow {
    protocol = "icmp"
  }

  source_ranges = [var.worker_subnet_cidr, var.connector_subnet_cidr]
}

# Firewall: Allow SSH via Identity-Aware Proxy (IAP) only — no public SSH open
resource "google_compute_firewall" "allow_iap_ssh" {
  name        = "julius-allow-iap-ssh-${var.environment}"
  network     = google_compute_network.vpc.id
  description = "Enables secure SSH access to GPU workers strictly through Google IAP."

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["julius-gpu-worker"]
}

# Firewall: Allow Google Load Balancing and health check probes
resource "google_compute_firewall" "allow_health_checks" {
  name        = "julius-allow-health-checks-${var.environment}"
  network     = google_compute_network.vpc.id
  description = "Allows Google health checkers to monitor worker nodes."

  allow {
    protocol = "tcp"
    ports    = ["8000", "8080"]
  }

  source_ranges = ["35.191.0.0/16", "130.211.0.0/22"]
  target_tags   = ["julius-gpu-worker"]
}

