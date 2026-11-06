# Julius Platform — Google Cloud Infrastructure as Code (Terraform)

This directory contains the production-ready Terraform Infrastructure-as-Code (IaC) configuration for deploying the **Julius AI Video Automation Platform** onto **Google Cloud Platform (GCP)** in the **India region (`asia-south1` / Mumbai)**.

---

## 1. Cloud Architecture Overview

```mermaid
flowchart TD
    subgraph Public["Public Internet"]
        Client[Client Application / Webhook]
    end

    subgraph GCP["Google Cloud Platform — asia-south1 (Mumbai, India)"]
        subgraph Serverless["Serverless API Layer"]
            CR[Cloud Run v2 Service: Julius REST API]
            Connector[Serverless VPC Access Connector]
        end

        subgraph VPC["Isolated VPC Network (julius-vpc)"]
            NAT[Cloud Router & Cloud NAT]
            
            subgraph WorkerSubnet["Worker Private Subnet (10.10.0.0/20)"]
                MIG[Compute Engine Regional MIG]
                W1["GPU Worker 1 (NVIDIA L4 / T4)"]
                W2["GPU Worker 2 (NVIDIA L4 / T4)"]
                MIG --> W1
                MIG --> W2
            end

            subgraph PSA["Private Services Access Peered Range"]
                SQL[(Cloud SQL PostgreSQL 16 Private IP)]
                Redis[(Memorystore Redis 7.0 Private IP)]
            end
        end

        subgraph ManagedServices["Google Managed Platform Services"]
            GCS_Up[GCS: Uploads Bucket]
            GCS_Scr[GCS: Scratch Bucket Lifecycle 3-7d]
            GCS_Rnd[GCS: Rendered Bucket Versioned]
            AR[Artifact Registry Docker Repositories]
            SM[Secret Manager: DB, Redis & LLM Keys]
            Mon[Cloud Monitoring & Logging]
        end
    end

    Client -->|HTTPS :443| CR
    CR --> Connector
    Connector -->|Private IP Query| SQL
    Connector -->|Private IP Task Queue| Redis
    CR -->|Signed URLs / Storage| GCS_Up
    CR -->|Read Secrets| SM

    W1 -->|XREADGROUP Streams| Redis
    W1 -->|Update State| SQL
    W1 -->|Read Source / Write Clips| GCS_Rnd
    W1 -->|Outbound HTTPS via Cloud NAT| NAT
    W1 -->|Pull Container| AR
    W1 -->|Read Secrets| SM

    NAT --> Public
```

---

## 2. Directory Structure

```
infrastructure/terraform/
├── versions.tf                       # Terraform and provider version constraints (Google >= 5.20)
├── providers.tf                      # Provider configuration (default labels, project, region)
├── variables.tf                      # Global input variables (default: asia-south1 / Mumbai)
├── outputs.tf                        # Root output exports
├── README.md                         # Comprehensive architecture, cost & deployment guide
├── backend/
│   ├── backend.tf.example            # GCS remote state backend configuration template
│   └── README.md                     # GCS state bucket bootstrap runbook
├── modules/
│   ├── networking/                   # VPC, subnets, firewall rules, Cloud NAT, Serverless VPC Access
│   ├── iam/                          # Dedicated service accounts (API SA, Worker SA) with least privilege
│   ├── secret_manager/               # Master DB password generator, API keys, secret IAM bindings
│   ├── storage/                      # GCS uploads, scratch (lifecycle rules), and rendered buckets
│   ├── artifact_registry/            # Docker container repositories for julius-api and julius-worker
│   ├── cloud_sql/                    # Private IP PostgreSQL 16 with automated backups and SSL
│   ├── memorystore/                  # Private IP Redis 7 task queue broker with AUTH
│   ├── cloud_run/                    # Cloud Run v2 API service with Serverless VPC Access & health checks
│   ├── gpu_workers/                  # Compute Engine MIG with NVIDIA L4/T4, Spot VMs & auto-scaling (0..N)
│   └── monitoring/                   # Cloud Monitoring dashboards, 5xx alert policies, and metrics
└── environments/
    ├── dev/                          # Cost-optimized: scaling to 0, Spot GPU VMs, minimal tiers
    ├── staging/                      # High-fidelity pre-production testing environment
    └── production/                   # Multi-zone HA: Regional Cloud SQL, Standard HA Redis, on-demand GPUs
```

---

## 3. Key Design & Security Principles

1. **Strictly Region-Locked to India:** All regional resources default to `asia-south1` (Mumbai, India) to maintain data residency and minimal network latency for Indian users and media pipelines. Secondary DR can target `asia-south2` (Delhi, India).
2. **Zero Public Database or Redis Exposure:** Both Cloud SQL (PostgreSQL) and Memorystore (Redis) are deployed strictly with private IP addresses accessible exclusively over Private Services Access peering within the VPC.
3. **Zero External Worker IPs:** Compute Engine GPU workers reside in a private subnet with `access_config` omitted (no public IP). Outbound connections (to pull container images or model weights) route through Google Cloud NAT.
4. **Least-Privilege Dedicated Identities:**
   - `julius-api-sa`: Authorized only for Cloud SQL client access, Secret Manager access, and object storage upload permissions.
   - `julius-worker-sa`: Authorized only for Artifact Registry image pulling, Cloud SQL updating, Redis queue operations, and GCS bucket access.
5. **No Committed Secrets:** Database passwords are generated dynamically using `random_password` and stored directly into Secret Manager. LLM API keys are populated as placeholders in Secret Manager.

---

## 4. Cost Awareness & Optimization Guidelines

Julius infrastructure is engineered to avoid runaway cloud costs through the following levers:

| Cost Driver | Development (`dev`) | Production (`prod`) | Cost Optimization Strategy |
| :--- | :--- | :--- | :--- |
| **GPU Workers** | `min_replicas = 0`, Spot VMs (`use_spot_instances = true`) | `min_replicas = 1`, On-demand VMs (`use_spot_instances = false`) | Scales to **zero instances** in development when no video rendering tasks are queued. Spot VMs reduce GPU compute costs by ~60-70%. |
| **Cloud Run API** | `min_instances = 0`, `cpu = 1`, `memory = 2Gi` | `min_instances = 2`, `cpu = 2`, `memory = 4Gi` | Scales to zero in dev during off-hours (`cpu_idle = true`). |
| **Cloud SQL** | `db-custom-1-3840` (Zonal) | `db-custom-4-15360` (Regional HA) | Zonal non-HA deployment in non-production environments. |
| **Memorystore Redis**| `BASIC` (1 GiB, single node) | `STANDARD_HA` (5 GiB, multi-zone replica) | Basic tier without standby replica in dev. |
| **Cloud Storage** | Scratch auto-deleted in 3 days | Scratch auto-deleted in 7 days, Rendered nearline in 30 days | Aggressive lifecycle rules delete intermediate audio WAVs and frame chunks. |

---

## 5. Step-by-Step Deployment Guide (When GCP Details Are Available)

> [!IMPORTANT]
> This repository currently contains **Infrastructure as Code only**. Do NOT run `terraform apply` until GCP billing and project credentials are confirmed.

### Step 1: Bootstrap Remote State
Follow [`backend/README.md`](backend/README.md) to create your state bucket in `asia-south1`:
```bash
gcloud auth login
export PROJECT_ID="your-project-id"
gsutil mb -p $PROJECT_ID -l asia-south1 -b on gs://julius-tfstate-${PROJECT_ID}
gsutil versioning set on gs://julius-tfstate-${PROJECT_ID}
```

### Step 2: Configure Environment Variables
Navigate to your desired environment:
```bash
cd infrastructure/terraform/environments/dev/
cp terraform.tfvars.example terraform.tfvars
```
Edit `terraform.tfvars` with your project ID:
```hcl
project_id = "your-actual-project-id"
region     = "asia-south1"
zone       = "asia-south1-a"
```

### Step 3: Configure Backend State
```bash
cp ../../backend/backend.tf.example backend.tf
```
Update `backend.tf` with your state bucket name:
```hcl
terraform {
  backend "gcs" {
    bucket = "julius-tfstate-your-actual-project-id"
    prefix = "julius/environments/dev"
  }
}
```

### Step 4: Initialize and Plan
```bash
# Initialize Terraform and download provider plugins
terraform init

# Review execution plan before creating any resources
terraform plan
```

### Step 5: Apply (Only When Ready)
```bash
terraform apply
```

---

## 6. Information Required Before Deployment

Before deploying this infrastructure to GCP, the following information must be provided:
1. **GCP Project ID:** An active Google Cloud project with billing enabled.
2. **Quota Verification:** Verify Compute Engine GPU quota in `asia-south1` (Mumbai) for `NVIDIA L4` (`GPUS_ALL_REGIONS` or `NVIDIA_L4_GPUS`).
3. **Domain Name (Optional):** Custom domain name if mapping a custom domain to Cloud Run via Cloud Load Balancing.
4. **Third-Party API Keys:** Live Google Gemini API Key and/or OpenAI API Key to populate Secret Manager.

