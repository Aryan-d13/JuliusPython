# Remote State Management & GCS Bootstrap Guide

This directory documents the bootstrapping process for managing Terraform state remotely in Google Cloud Storage (GCS) with automatic locking and state versioning.

---

## 1. Prerequisites

Before configuring remote state, ensure you have:
1. A valid Google Cloud Platform (GCP) Account with an active billing account.
2. The `gcloud` CLI installed and authenticated.
3. Your chosen GCP Project ID.

---

## 2. Bootstrapping the GCS State Bucket

State buckets must be created **before** running `terraform init` with a GCS backend.

Run the following commands using `gcloud` and `gsutil` (or Cloud Shell), targeting the **`asia-south1` (Mumbai, India)** region:

```bash
# 1. Authenticate with Google Cloud
gcloud auth login
gcloud auth application-default login

# 2. Select your GCP project
export PROJECT_ID="YOUR_GCP_PROJECT_ID_HERE"
gcloud config set project $PROJECT_ID

# 3. Enable the Cloud Storage API
gcloud services enable storage.googleapis.com

# 4. Create the Terraform State GCS Bucket in asia-south1 (Mumbai)
# Note: Bucket names must be globally unique across all GCP customers.
export STATE_BUCKET="julius-tfstate-${PROJECT_ID}"
gsutil mb -p $PROJECT_ID -l asia-south1 -b on gs://${STATE_BUCKET}

# 5. Enable Object Versioning (Critical: protects against state corruption/loss)
gsutil versioning set on gs://${STATE_BUCKET}

# 6. Verify bucket creation
gsutil ls -L -b gs://${STATE_BUCKET}
```

---

## 3. Configuring Remote State for Environments

Each environment (`dev`, `staging`, `production`) maintains an isolated state file via GCS object prefixes.

For each environment:
1. Navigate to `environments/<env>/` (e.g. `environments/dev/`).
2. Copy `backend.tf.example` to `backend.tf`:
   ```bash
   cp ../../backend/backend.tf.example backend.tf
   ```
3. Update `backend.tf` with your actual state bucket and environment name:
   ```hcl
   terraform {
     backend "gcs" {
       bucket = "julius-tfstate-YOUR_GCP_PROJECT_ID_HERE"
       prefix = "julius/environments/dev"
     }
   }
   ```
4. Initialize Terraform:
   ```bash
   terraform init
   ```

