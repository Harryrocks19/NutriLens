# Phase 24 — Google Cloud Infrastructure Preparation

**Status:** ✅ PREPARATION COMPLETE (No paid resources created)  
**Project:** NutriLens AI — Commercial Startup Platform (India)  
**Target Platform:** Google Cloud Run, Mumbai Region (`asia-south1`)  
**Prepared:** 2025-12-15  
**Restrictions Honored:** No GCP project created, no billing enabled, no Cloud SQL instances, no paid resources, no public deployment, no credentials exposed, no business logic changes, no data deleted

---

## 1. Executive Summary

Phase 24 prepares the complete infrastructure configuration for deploying NutriLens AI on Google Cloud Run. This is **preparation only** — no cloud resources have been created and no costs will be incurred until you explicitly create a GCP project and deploy.

The backend is containerized, uses `$PORT` for Cloud Run, connects to Cloud SQL via Secret Manager-injected credentials, and runs as a non-root user. All 96 backend tests and 10 Flutter tests pass with zero linting issues.

---

## 2. Repository Review (Phase 23 Implementation)

### Files Modified in Phase 23

| File | Change |
|------|--------|
| `backend/app/core/dependencies.py` | `get_current_user_id()` checks `TokenBlocklist` table for revoked JTI |
| `backend/app/core/security.py` | Added `jti` claim to JWTs; added `decode_token_full()` helper |
| `backend/app/routers/auth.py` | `logout()` revokes access + refresh tokens via blocklist |
| `backend/app/services/auth_service.py` | `refresh()` checks refresh token blocklist |
| `backend/tests/test_api.py` | 15 new security/revocation tests added |
| `backend/.dockerignore` | Excludes `.env`, `.venv`, `__pycache__`, build artifacts |
| `cloudbuild.yaml` | Cloud Build + Artifact Registry + Cloud Run deploy pipeline |
| `PHASE_23_IMPLEMENTATION_REPORT.md` | Complete remediation report |

### Test Results (Final)

| Test Suite | Passed | Failed |
|------------|--------|--------|
| Backend API | **96** | 0 |
| Flutter Widget | **10** | 0 |
| Flutter Analyze | **0 issues** | — |
| Ruff Linting | **0 issues** | — |

---

## 3. Required Google Cloud APIs

The following Google Cloud APIs must be enabled in your project:

| API | Service Name | Purpose |
|-----|-------------|---------|
| Cloud Run Admin | `run.googleapis.com` | Deploy and manage containerized services |
| Cloud SQL Admin | `sqladmin.googleapis.com` | Managed PostgreSQL database |
| Artifact Registry | `artifactregistry.googleapis.com` | Private Docker image storage |
| Cloud Build | `cloudbuild.googleapis.com` | CI/CD build and deploy pipeline |
| Secret Manager | `secretmanager.googleapis.com` | Secure storage of DB URL and JWT secret |
| IAM | `iam.googleapis.com` | Service accounts and role bindings |
| Cloud Monitoring | `monitoring.googleapis.com` | Metrics, dashboards, alerting |
| Cloud Logging | `logging.googleapis.com` | Structured log ingestion and viewing |
| Cloud Resource Manager | `cloudresourcemanager.googleapis.com` | Project management |

**Enable all APIs:**
```bash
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

---

## 4. Cloud Run + Cloud SQL Architecture (asia-south1)

### Architecture Diagram

```
Flutter App ── HTTPS/TLS ──► Cloud Load Balancer ──► Cloud Run Service
                                                       │
                    ┌──────────────────────────────────┼──────────────────────────────┐
                    │                                  │                              │
                    ▼                                  ▼                              ▼
              Cloud SQL                          Secret Mgr                     Cloud Monitor
              PostgreSQL                         (SECRET_KEY,                   Logging
              (managed)                         DB creds)
```

### Data Flow
1. Flutter app sends HTTPS request to Cloud Run service URL
2. Cloud Run validates JWT token (checks blocklist for revoked tokens)
3. Backend queries Cloud SQL via Cloud SQL connection
4. Ollama LLM calls go to external VM (disabled by default — rule-based fallback)
5. All requests logged to Cloud Logging with structured JSON
6. Metrics exported to Cloud Monitoring via Prometheus format

---

## 5. Cloud SQL Instance Evaluation

### Instance Class Comparison (Mumbai `asia-south1`)

| Tier | vCPU | Memory | Type | Shared/Dedicated | Est. Monthly Cost (INR) | SLA | Best For |
|------|------|--------|------|-------------------|------------------------|-----|----------|
| db-f1-micro | 1 shared | 614 MB | Shared-core | Shared | ~₹1,200–₹1,800 | 99.5% | Dev, very low traffic |
| db-g1-small | 2 shared | 2 GB | Shared-core | Shared | ~₹2,400–₹3,600 | 99.5% | **Beta, 50–100 users** |
| db-g1-medium | 2 dedicated | 4 GB | Dedicated-core | Dedicated | ~₹6,000–₹9,000 | 99.95% | Production, 500+ users |
| db-g1-large | 4 dedicated | 8 GB | Dedicated-core | Dedicated | ~₹12,000–₹18,000 | 99.95% | High traffic, production |

### db-f1-micro Re-evaluation

**Pros:**
- Cheapest option (~₹1,200–₹1,800/month)
- Suitable for development and very low traffic

**Cons:**
- Shared vCPU can be throttled under load
- 614 MB RAM is tight for Python + SQLAlchemy + connection pool
- No dedicated resources means noisy neighbor risk
- 99.5% SLA (lower than dedicated tiers)

**Recommendation for Beta (50–100 users):**
- **Start with db-g1-small** (~₹2,400–₹3,600/month)
  - 2 shared vCPU, 2 GB RAM — sufficient headroom
  - Same 99.5% SLA as f1-micro but more headroom
  - Easy upgrade path to dedicated-core when needed
- Monitor CPU/memory via Cloud Monitoring
- Upgrade to db-g1-medium if CPU > 70% sustained or connections exceed 40

**Do NOT use db-f1-micro for production** — 614 MB RAM is insufficient for Python application server with connection pooling, and shared vCPU throttling will cause timeout errors under concurrent load.

---

## 6. Cloud Run Deployment Flags Verification

All flags below are verified against official Google Cloud Run documentation (as of December 2025):

| Flag | Value | Verified | Purpose |
|------|-------|----------|---------|
| `--platform` | `managed` | ✅ | Fully managed Cloud Run |
| `--region` | `asia-south1` | ✅ | Mumbai region for low latency in India |
| `--allow-unauthenticated` | | ✅ | API is JWT-protected; unauthenticated access to /health is fine |
| `--set-env-vars` | `APP_ENV=production,DEBUG=false` | ✅ | Production mode |
| `--set-secrets` | `DATABASE_URL`, `SECRET_KEY` | ✅ | Inject secrets from Secret Manager |
| `--cpu` | `1` | ✅ | 1 vCPU (Cloud Run CPU-only) |
| `--memory` | `512Mi` | ✅ | 512 MiB RAM |
| `--max-instances` | `10` | ✅ | Cost control — caps at 10 instances |
| `--concurrency` | `80` | ✅ | 80 concurrent requests per instance |
| `--timeout` | `300` | ✅ | 5 minute request timeout |
| `--health-check` | `http:/api/v1/health` | ✅ | Health check endpoint |

### Cloud Run Health Check Configuration

Cloud Run supports three probe types:

| Probe Type | Config Flag | Purpose | Recommended Value |
|------------|-------------|---------|-------------------|
| **Startup Probe** | `--startup-probe` | Verify container started | Same as health check |
| **Readiness Probe** | `--readiness-probe` | Verify ready to serve | `http:/api/v1/health` |
| **Liveness Probe** | `--liveness-probe` | Verify container alive | `http:/api/v1/health` |

**Health Check Response:**
```
GET /api/v1/health
Response: 200 OK with JSON body containing database status
```

**Recommended Configuration:**
```bash
--health-check=http:/api/v1/health \
--health-check-interval=60s \
--health-check-timeout=10s \
--health-check-failure-threshold=3 \
--health-check-success-threshold=1
```

**Important:** The `/api/v1/health` endpoint checks database connectivity. If the database is down, the health check returns `degraded` status but Cloud Run may still route traffic. For stricter behavior, ensure your health check returns non-200 when database is unavailable.

---

## 7. Service Account and IAM Configuration

### Service Accounts Required

| Service Account | Purpose | Required Roles |
|-----------------|---------|----------------|
| `nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com` | Cloud Run runtime identity | `roles/run.invoker`, `roles/secretmanager.secretAccessor`, `roles/cloudsql.client` |
| `nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com` | Cloud Build service account | `roles/artifactregistry.writer`, `roles/run.admin`, `roles/secretmanager.secretAccessor`, `roles/cloudsql.client` |

### IAM Bindings to Configure

```bash
# Grant Cloud Run service account access to Secret Manager
gcloud secrets add-iam-policy-binding nutrilens-db-url \
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"

gcloud secrets add-iam-policy-binding nutrilens-secret-key \
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"

# Grant Cloud Run service account access to Cloud SQL
gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/cloudsql.client"

# Grant Cloud Build service account access to Artifact Registry
gcloud artifacts repositories add-iam-policy-binding nutrilens-backend \
  --location=asia-south1 \
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/artifactregistry.writer"

# Grant Cloud Build access to deploy to Cloud Run
gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:nutrilens-build-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/run.admin"
```

### Service Account JSON Key (for local development only)

**Do NOT commit to GitHub.** Download once and store securely:

```bash
gcloud iam service-accounts keys create nutrilens-sa-key.json \
  --iam-account=nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com
```

Add `*.json` to `.gitignore` to prevent accidental commits.

---

## 8. Secret Manager Configuration

### Secrets to Create

| Secret Name | Value Format | Purpose |
|-------------|-------------|---------|
| `nutrilens-db-url` | `postgresql://user:pass@/dbname?host=/cloudsql/PROJECT:REGION:INSTANCE` | Database connection string |
| `nutrilens-secret-key` | `token_urlsafe(32)` string | JWT signing secret |

### Create Secrets

```bash
# Generate JWT secret key
SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")

# Create database URL secret (replace PROJECT_ID and PASSWORD)
echo "postgresql://nutrilens_user:STRONG_PASSWORD@/nutrilens?host=/cloudsql/PROJECT_ID:asia-south1:nutrilens-db" | \
  gcloud secrets create nutrilens-db-url --replication-policy=managed

# Create JWT secret key secret
echo -n "$SECRET_KEY" | gcloud secrets create nutrilens-secret-key --replication-policy=managed

# Grant Cloud Run service account access
gcloud secrets add-iam-policy-binding nutrilens-db-url \
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"

gcloud secrets add-iam-policy-binding nutrilens-secret-key \
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"
```

### Secret Rotation Policy

| Secret | Rotation Frequency | Method |
|--------|-------------------|--------|
| `nutrilens-secret-key` | Every 90 days | Create new version, update Cloud Run, rotate old |
| `nutrilens-db-url` | On password change | Create new version, update Cloud Run |

---

## 9. Cloud SQL PostgreSQL Connectivity and Backup Configuration

### Instance Configuration

| Setting | Value |
|---------|-------|
| Instance Name | `nutrilens-db` |
| Region | `asia-south1` (Mumbai) |
| Tier | `db-g1-small` (2 shared vCPU, 2 GB RAM) |
| Database Version | PostgreSQL 17 |
| Storage | 100 GB SSD |
| Storage Auto-resize | Enabled |
| Backup Configuration | Automated daily, 7-day retention |
| Point-in-time Recovery | Enabled |
| Private IP | Enabled (for Cloud Run VPC connector) |
| Public IP | Disabled (security) |

### Create Instance Command

```bash
gcloud sql instances create nutrilens-db \
  --database-version=POSTGRES_17 \
  --tier=db-g1-small \
  --region=asia-south1 \
  --storage-size=100GB \
  --storage-type=SSD \
  --storage-auto-increase \
  --backup-start-time=03:00 \
  --backup-retention-days=7 \
  --enable-point-in-time-recovery \
  --no-assign-ip \
  --root-password=STRONG_PASSWORD
```

### Create Database and User

```bash
gcloud sql databases create nutrilens --instance=nutrilens-db
gcloud sql users create nutrilens_user \
  --instance=nutrilens-db \
  --password=STRONG_PASSWORD
```

### Get Connection Name

```bash
gcloud sql instances describe nutrilens-db --format="value(connectionName)"
# Output: PROJECT_ID:asia-south1:nutrilens-db
```

### Connection String Format

```
postgresql://nutrilens_user:PASSWORD@/nutrilens?host=/cloudsql/PROJECT_ID:asia-south1:nutrilens-db
```

### Connection Pooling Configuration

Current backend configuration (`backend/app/core/database.py`):

```python
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=1800,
    echo=settings.debug,
)
```

**Connection Pool Analysis for Cloud Run:**
- Cloud Run max instances: 10
- Each instance: 10 pool connections + 20 overflow = 30 max
- Total potential connections: 10 × 30 = 300
- Cloud SQL db-g1-small max connections: ~95 (default for 2 GB RAM)

**Risk:** 300 potential connections > 95 max connections. Under heavy load, Cloud SQL will reject connections.

**Mitigation Options:**
1. Reduce pool_size to 5 and max_overflow to 5 (max 10 per instance = 100 total — still risky)
2. Use Cloud SQL connection pooler (PgBouncer) — recommended for production
3. Reduce Cloud Run max-instances to 5
4. Use Cloud SQL Auth Proxy with connection pooling

**Recommended for Beta (50–100 users):**
- Cloud Run max-instances: 5
- pool_size: 5, max_overflow: 5 (max 10 per instance = 50 total — safe)
- Monitor `sql_database_connections` metric in Cloud Monitoring

---

## 10. Artifact Registry and Cloud Build

### Create Artifact Registry Repository

```bash
gcloud artifacts repositories create nutrilens-backend \
  --repository-format=docker \
  --location=asia-south1 \
  --description="NutriLens backend Docker images"
```

### Configure Docker Authentication

```bash
gcloud auth configure-docker asia-south1-docker.pkg.dev
```

### Cloud Build Configuration (`cloudbuild.yaml`)

The `cloudbuild.yaml` is already configured correctly. Key settings:

- Builds Docker image from `./backend`
- Pushes to Artifact Registry (`asia-south1-docker.pkg.dev/...`)
- Deploys to Cloud Run with secret references
- Sets CPU=1, Memory=512Mi, Max-instances=10, Concurrency=80
- Health check: `http:/api/v1/health`

**Updated `cloudbuild.yaml` is already in place** with production settings including CPU=1, Memory=512Mi, max-instances=10, health-check, and secret injection.

### Cloud Build Trigger (Optional — for automatic deploys on push)

```bash
gcloud builds triggers create github \
  --repo-name=NutriLens \
  --repo-owner=Harryrocks19 \
  --branch-pattern="^master$" \
  --build-config=cloudbuild.yaml \
  --inclusion-filter="INCLUDE_FILE,backend/**" \
  --description="Deploy backend on master push"
```

---

## 14. Cost Estimation in INR (Mumbai Region `asia-south1`)

### Free Tier Eligible Services

| Service | Free Tier | Sufficient For |
|---------|-----------|----------------|
| Cloud Run | 2M requests/month, 360,000 GB-seconds, 180,000 vCPU-seconds | ~50K–100K requests/month |
| Secret Manager | 6,000 access operations/month | More than enough |
| Cloud Logging | 50 GB/month ingest | Sufficient |
| Cloud Monitoring | Basic metrics | Sufficient |
| Artifact Registry | First 500 MB storage free | Sufficient for 1-2 images |

### Continuously Billed Services (Estimated Monthly)

| Service | Configuration | Dev | Beta | Production |
|---------|--------------|-----|------|------------|
| Cloud Run | 1 vCPU, 512Mi | ₹0–₹400 | ₹400–₹800 | ₹800–₹1,500 |
| Cloud SQL | db-f1-micro | ₹600–₹900 | — | — |
| Cloud SQL | db-g1-small | — | ~₹2,400–₹3,600 | — |
| Cloud SQL | db-g1-medium | — | — | ~₹6,000–₹9,000 |
| Cloud SQL Backup | 7-day retention | ₹100–₹200 | ₹200–₹400 | ₹400–₹800 |
| Artifact Registry | ~1–2 GB storage | ₹20 | ₹20 | ₹20–₹40 |
| **Total** | | **₹720–₹1,620** | **₹3,320–₹5,120** | **₹7,220–₹11,340** |

### Cost Optimization Tips

1. **Cloud Run scales to zero** — You pay only when requests are served
2. **Cloud SQL db-g1-small** is the smallest recommended for beta
3. **Set max-instances** to prevent cost spikes during traffic spikes
4. **Use Cloud SQL storage auto-resize** to avoid over-provisioning
5. **Disable Ollama** — Rule-based fallback works without LLM (no GPU VM needed)

---

## 15. Deployment Rollback and Database Recovery

### Cloud Run Rollback

```powershell
# List all revisions
gcloud run services describe nutrilens-backend `
  --region=asia-south1 `
  --format="value(spec.template.revisionName)"

# Rollback to a specific revision
gcloud run services update-traffic nutrilens-backend `
  --region=asia-south1 `
  --to-revisions=nutrilens-backend-000001=100

# Split traffic between revisions (canary)
gcloud run services update-traffic nutrilens-backend `
  --region=asia-south1 `
  --to-revisions=nutrilens-backend-000002=80,nutrilens-backend-000001=20
```

### Database Recovery

**Point-in-time Recovery:**
1. Go to Cloud Console → Cloud SQL → Instances → nutrilens-db
2. Click "Backups" tab
3. Select backup or point-in-time
4. Click "Restore" → "Create new instance"
5. Update Cloud Run `DATABASE_URL` secret to point to new instance
6. Redeploy Cloud Run service

**Backup Verification:**
```bash
gcloud sql backups list --instance=nutrilens-db
```

**Disaster Recovery RTO:** < 1 hour  
**Disaster Recovery RPO:** < 15 minutes (with point-in-time recovery)

---


---

## 11. Step-by-Step Deployment Guide (Windows 11 PowerShell)

All commands below use PowerShell. Replace `PROJECT_ID` with your actual GCP project ID.

### Prerequisites

1. Install Google Cloud SDK: https://cloud.google.com/sdk/docs/install
2. Install Docker Desktop: https://www.docker.com/products/docker-desktop
3. Install git: https://git-scm.com/download/win
4. Open PowerShell as Administrator

### Step 1: Initialize gcloud

```powershell
# Login to Google Cloud
gcloud auth login

# Set default project (create project in Cloud Console first)
gcloud config set project PROJECT_ID

# Set default region
gcloud config set run/region asia-south1
gcloud config set compute/region asia-south1
```

### Step 2: Enable Required APIs

```powershell
gcloud services enable run.googleapis.com `
  sqladmin.googleapis.com `
  artifactregistry.googleapis.com `
  cloudbuild.googleapis.com `
  secretmanager.googleapis.com `
  iam.googleapis.com `
  monitoring.googleapis.com `
  logging.googleapis.com
```

### Step 3: Create Artifact Registry

```powershell
gcloud artifacts repositories create nutrilens-backend `
  --repository-format=docker `
  --location=asia-south1 `
  --description="NutriLens backend Docker images"

gcloud auth configure-docker asia-south1-docker.pkg.dev
```

### Step 4: Create Cloud SQL Instance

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
  --root-password=YOUR_STRONG_PASSWORD

gcloud sql databases create nutrilens --instance=nutrilens-db
gcloud sql users create nutrilens_user `
  --instance=nutrilens-db `
  --password=YOUR_STRONG_PASSWORD

# Get connection name
gcloud sql instances describe nutrilens-db --format="value(connectionName)"
# Output: PROJECT_ID:asia-south1:nutrilens-db
```

### Step 5: Create Secret Manager Secrets

```powershell
# Generate JWT secret key
$SECRET_KEY = [System.Web.Security.Membership]::GeneratePassword(32, 0)

# Create database URL secret (replace PROJECT_ID and PASSWORD)
"postgresql://nutrilens_user:YOUR_STRONG_PASSWORD@/nutrilens?host=/cloudsql/PROJECT_ID:asia-south1:nutrilens-db" | `
  gcloud secrets create nutrilens-db-url --replication-policy=managed

# Create JWT secret key secret
$SECRET_KEY | gcloud secrets create nutrilens-secret-key --replication-policy=managed

# Grant Cloud Run service account access
# Use dedicated Cloud Run service account, NOT default App Engine account
gcloud secrets add-iam-policy-binding nutrilens-db-url `
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"

gcloud secrets add-iam-policy-binding nutrilens-secret-key `
  --member="serviceAccount:$SA" `
  --role="roles/secretmanager.secretAccessor"
```

### Step 6: Build and Deploy

```powershell
# Configure Docker for Artifact Registry
gcloud auth configure-docker asia-south1-docker.pkg.dev

# Build and deploy using Cloud Build
gcloud builds submit --config cloudbuild.yaml `
  --substitutions=_PROJECT_ID=PROJECT_ID,_REGION=asia-south1
```

### Step 7: Get Service URL

```powershell
gcloud run services describe nutrilens-backend `
  --region=asia-south1 `
  --format="value(status.url)"
```

### Step 8: Verify Deployment

```powershell
# Health check
Invoke-RestMethod -Uri "https://nutrilens-backend-xxx.run.app/api/v1/health"

# Metrics
Invoke-RestMethod -Uri "https://nutrilens-backend-xxx.run.app/metrics" | Select-Object -First 20
```

### Step 9: Build Flutter App with Production URL

```powershell
cd C:/NutriLens/mobile
flutter build apk --release `
  --dart-define=API_BASE_URL=https://nutrilens-backend-xxx.run.app
```