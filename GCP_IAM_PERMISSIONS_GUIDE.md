# GCP IAM Permissions Guide — NutriLens AI

**Target Platform:** Google Cloud Run, Mumbai Region (`asia-south1`)  
**Principle:** Least Privilege — each service account has only the permissions it needs  

---

## Service Accounts Overview

| Service Account | Purpose | Used By |
|-----------------|---------|---------|
| `nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com` | Cloud Run runtime identity | Backend container at runtime |
| `nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com` | Cloud Build identity | CI/CD pipeline (build + deploy) |

---

## Cloud Run Runtime Service Account (`nutrilens-sa`)

This account is used by the Cloud Run container to access Google Cloud services at runtime.

### Required IAM Roles

| Role | Resource | Reason |
|------|----------|--------|
| `roles/secretmanager.secretAccessor` | `nutrilens-db-url` secret | Read database connection URL |
| `roles/secretmanager.secretAccessor` | `nutrilens-secret-key` secret | Read JWT signing key |
| `roles/cloudsql.client` | Project | Connect to Cloud SQL via private IP |
| `roles/logging.logWriter` | Project | Write application logs to Cloud Logging |
| `roles/monitoring.metricWriter` | Project | Write custom metrics to Cloud Monitoring |
### What This Account CANNOT Do

- ❌ Cannot create or modify Cloud SQL instances
- ❌ Cannot deploy Cloud Run services
- ❌ Cannot push to Artifact Registry
- ❌ Cannot manage IAM policies
- ❌ Cannot access other secrets not explicitly granted

---

## Cloud Build Service Account (`nutrilens-build-sa`)

This account is used by Cloud Build to build Docker images and deploy to Cloud Run.

### Required IAM Roles

| Role | Resource | Reason |
|------|----------|--------|
| `roles/artifactregistry.writer` | `nutrilens-backend` repository | Push Docker images |
| `roles/run.admin` | Project | Deploy to Cloud Run |
| `roles/secretmanager.secretAccessor` | `nutrilens-db-url` secret | Read database URL during deploy |
| `roles/secretmanager.secretAccessor` | `nutrilens-secret-key` secret | Read JWT key during deploy |
| `roles/cloudsql.client` | Project | Cloud SQL connectivity during deployment |
| `roles/storage.objectAdmin` | Project | Manage build artifacts in Cloud Storage |

### What This Account CANNOT Do

- ❌ Cannot invoke the Cloud Run service (no `run.invoker`)
- ❌ Cannot manage IAM policies for other accounts
- ❌ Cannot create or delete Cloud SQL instances
### IAM Commands — Cloud Run Runtime Service Account

```powershell
# Secret Manager — database URL
gcloud secrets add-iam-policy-binding nutrilens-db-url `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"

# Secret Manager — JWT secret key
gcloud secrets add-iam-policy-binding nutrilens-secret-key `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"

# Cloud SQL client access
gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/cloudsql.client"

# Logging
gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/logging.logWriter"

# Monitoring
gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/monitoring.metricWriter"
```

### IAM Commands — Cloud Build Service Account

```powershell
# Artifact Registry — push images
gcloud artifacts repositories add-iam-policy-binding nutrilens-backend `
  --location=asia-south1 `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/artifactregistry.writer"

# Cloud Run — deploy service
gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/run.admin"

# Secret Manager — read secrets during deploy
gcloud secrets add-iam-policy-binding nutrilens-db-url `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"

gcloud secrets add-iam-policy-binding nutrilens-secret-key `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"

# Cloud SQL client
gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/cloudsql.client"

# Storage — build artifacts
gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/storage.objectAdmin"
# Storage — build artifacts
gcloud projects add-iam-policy-binding PROJECT_ID `
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/storage.objectAdmin"

- ❌ Cannot manage VPC networks

---

## Summary: All IAM Bindings

| # | Command | Account | Role | Resource |
|---|---------|---------|------|----------|
| 1 | secrets add-iam-policy-binding nutrilens-db-url | nutrilens-sa | secretAccessor | nutrilens-db-url |
| 2 | secrets add-iam-policy-binding nutrilens-secret-key | nutrilens-sa | secretAccessor | nutrilens-secret-key |
| 3 | projects add-iam-policy-binding PROJECT_ID | nutrilens-sa | cloudsql.client | Project |
| 4 | projects add-iam-policy-binding PROJECT_ID | nutrilens-sa | logging.logWriter | Project |
| 5 | projects add-iam-policy-binding PROJECT_ID | nutrilens-sa | monitoring.metricWriter | Project |
| 6 | artifacts repositories add-iam-policy-binding | nutrilens-build-sa | artifactregistry.writer | nutrilens-backend |
| 7 | projects add-iam-policy-binding PROJECT_ID | nutrilens-build-sa | run.admin | Project |
| 8 | secrets add-iam-policy-binding nutrilens-db-url | nutrilens-build-sa | secretAccessor | nutrilens-db-url |
| 9 | secrets add-iam-policy-binding nutrilens-secret-key | nutrilens-build-sa | secretAccessor | nutrilens-secret-key |
| 10 | projects add-iam-policy-binding PROJECT_ID | nutrilens-build-sa | cloudsql.client | Project |
| 11 | projects add-iam-policy-binding PROJECT_ID | nutrilens-build-sa | storage.objectAdmin | Project |
```
- ❌ Cannot manage VPC networks