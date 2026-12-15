# GCP Deployment Guide — NutriLens AI

**Target Platform:** Google Cloud Run, Mumbai Region (`asia-south1`)  
**Audience:** Beginner (Windows 11 PowerShell)  
**Status:** Preparation only — No GCP resources created  

---

## Prerequisites

Before starting, install the following on Windows 11:

| Tool | Download |
|------|----------|
| Google Cloud SDK (gcloud) | https://cloud.google.com/sdk/docs/install |
| Docker Desktop | https://www.docker.com/products/docker-desktop |
| Git | https://git-scm.com/download/win |
| PowerShell | Built into Windows 11 |

Open PowerShell as Administrator for all commands.
---

## Step 1: Create GCP Project (Manual — Cloud Console)

1. Go to https://console.cloud.google.com/
2. Click "Select a project" → "New Project"
3. Project name: `nutrilens-ai`
4. Note your **Project ID** (e.g., `nutrilens-ai-2025`)
5. Enable billing in the Cloud Console

> ⚠️ You must create the project and enable billing manually. This cannot be done via CLI.

---

## Step 2: Set Default Project and Region

```powershell
# Login to Google Cloud
gcloud auth login

# Set default project (replace with your actual project ID)
gcloud config set project nutrilens-ai-2025

# Set default region
gcloud config set run/region asia-south1
gcloud config set compute/region asia-south1
```

---

## Step 3: Enable Required APIs

```powershell
gcloud services enable run.googleapis.com `
  sqladmin.googleapis.com `
  artifactregistry.googleapis.com `
  cloudbuild.googleapis.com `
  secretmanager.googleapis.com `
  iam.googleapis.com `
  monitoring.googleapis.com `
  logging.googleapis.com `
  cloudresourcemanager.googleapis.com
```

Verify all APIs are enabled:
```powershell
gcloud services list --enabled
```

---

## Step 4: Create Service Accounts

### 4.1 Cloud Run Runtime Service Account

```powershell
gcloud iam service-accounts create nutrilens-sa `
  --display-name="NutriLens Cloud Run Runtime" `
  --project=$PROJECT_ID
```

### 4.2 Cloud Build Service Account

```powershell
gcloud iam service-accounts create nutrilens-build-sa `
  --display-name="NutriLens Cloud Build" `
  --project=$PROJECT_ID
---

## Step 5: Create Artifact Registry Repository

```powershell
gcloud artifacts repositories create nutrilens-backend `
  --repository-format=docker `
  --location=asia-south1 `
  --description="NutriLens backend Docker images"

# Configure Docker authentication
gcloud auth configure-docker asia-south1-docker.pkg.dev
```

---

## Step 6: Create Cloud SQL Instance

```powershell
gcloud sql instances create nutrilens-db `
  --database-version=POSTGRES_17 `
  --tier=db-g1-small `
  --region=asia-south1 `
  --storage-size=100GB `
  --storage-type=SSD `
  --storage-auto-increase `
  --backup-start-time=03:00 `
  --backup-retention-days=7 `
  --enable-point-in-time-recovery `
  --no-assign-ip `
  --root-password=STRONG_PASSWORD

gcloud sql databases create nutrilens --instance=nutrilens-db

gcloud sql users create nutrilens_user `
  --instance=nutrilens-db `
  --password=STRONG_PASSWORD

# Get connection name (needed for Secret Manager)
gcloud sql instances describe nutrilens-db --format="value(connectionName)"
# Output: PROJECT_ID:asia-south1:nutrilens-db
```

---

## Step 7: Create Secret Manager Secrets

```powershell
# Step 7a: Generate JWT secret key (do NOT print it)
$SECRET_KEY = [System.Web.Security.Membership]::GeneratePassword(32, 0)

# Step 7b: Create database URL secret
$DB_URL = "postgresql://nutrilens_user:STRONG_PASSWORD@/nutrilens?host=/cloudsql/PROJECT_ID:asia-south1:nutrilens-db"
$DB_URL | Out-File -Encoding ASCII -FilePath ./db_url_secret.txt
gcloud secrets create nutrilens-db-url --replication-policy=managed --data-file=./db_url_secret.txt
Remove-Item ./db_url_secret.txt

# Step 7c: Create JWT secret key secret
$SECRET_KEY | Out-File -Encoding ASCII -FilePath ./jwt_secret.txt
gcloud secrets create nutrilens-secret-key --replication-policy=managed --data-file=./jwt_secret.txt
Remove-Item ./jwt_secret.txt
```

---

## Step 8: Grant IAM Permissions

### 8.1 Cloud Run Service Account → Secret Manager

```powershell
gcloud secrets add-iam-policy-binding nutrilens-db-url `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"

gcloud secrets add-iam-policy-binding nutrilens-secret-key `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"
```

### 8.2 Cloud Run Service Account → Cloud SQL

```powershell
gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/cloudsql.client"

gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/logging.logWriter"

gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/monitoring.metricWriter"
```

### 8.3 Cloud Build Service Account → Artifact Registry

```powershell
gcloud artifacts repositories add-iam-policy-binding nutrilens-backend `
  --location=asia-south1 `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/artifactregistry.writer"
```

### 8.4 Cloud Build Service Account → Cloud Run

```powershell
gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/run.admin"
```

### 8.5 Cloud Build Service Account → Secret Manager

```powershell
gcloud secrets add-iam-policy-binding nutrilens-db-url `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"

gcloud secrets add-iam-policy-binding nutrilens-secret-key `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"

---

## Step 9: Create VPC Network and Connector
## Step 9: Create VPC Network and Connector

```powershell
# 9a: Create VPC network
gcloud compute networks create nutrilens-vpc `
  --subnet-mode=custom `
  --project=$PROJECT_ID

# 9b: Create subnet
gcloud compute networks subnets create nutrilens-subnet `
  --network=nutrilens-vpc `
  --region=asia-south1 `
  --range=10.0.0.0/24 `
  --project=$PROJECT_ID

# 9c: Create VPC connector for Cloud Run
gcloud compute networks vpc-access connectors create nutrilens-vpc-connector `
  --region=asia-south1 `
  --network=nutrilens-vpc `
  --range=10.0.1.0/28 `
  --project=$PROJECT_ID
```

---

## Step 10: Build and Deploy

```powershell
# Configure Docker for Artifact Registry
gcloud auth configure-docker asia-south1-docker.pkg.dev

# Build and deploy using Cloud Build
gcloud builds submit --config cloudbuild.yaml `
  --substitutions=_PROJECT_ID=PROJECT_ID,_REGION=asia-south1
```

---

## Step 11: Verify Deployment

```powershell
# Get service URL
gcloud run services describe nutrilens-backend `
  --region=asia-south1 `
  --format="value(status.url)"

# Health check
Invoke-RestMethod -Uri "https://nutrilens-backend-xxx.run.app/api/v1/health"

# Metrics
Invoke-RestMethod -Uri "https://nutrilens-backend-xxx.run.app/metrics" | Select-Object -First 20
```

---

## Step 12: Build Flutter App with Production URL

```powershell
cd C:/NutriLens/mobile
flutter build apk --release `
  --dart-define=API_BASE_URL=https://nutrilens-backend-xxx.run.app
```

---

## Quick Reference: All gcloud Commands

| Step | Command |
|------|---------|
| Login | `gcloud auth login` |
| Set project | `gcloud config set project PROJECT_ID` |
| Enable APIs | `gcloud services enable ...` |
| Create SA | `gcloud iam service-accounts create nutrilens-sa` |
| Create registry | `gcloud artifacts repositories create nutrilens-backend` |
| Create SQL | `gcloud sql instances create nutrilens-db` |
| Create secrets | `gcloud secrets create nutrilens-db-url` |
| IAM bindings | `gcloud secrets add-iam-policy-binding ...` |
| Create VPC | `gcloud compute networks create nutrilens-vpc` |
| Deploy | `gcloud builds submit --config cloudbuild.yaml` |
| Verify | `gcloud run services describe nutrilens-backend` |
```