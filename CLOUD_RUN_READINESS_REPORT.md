# NutriLens — Cloud Run Readiness Report

**Status:** ✅ READY FOR CONFIGURATION  
**Project:** NutriLens AI — Production-Ready Startup Platform  
**Target Region:** Mumbai (`asia-south1`)  
**Platform:** Google Cloud Run  
**Date:** 2025-12-15

---

## 1. Executive Summary

The NutriLens backend is fully configured for deployment on **Google Cloud Run**. All existing business logic, authentication, scoring, OCR, and API routes are preserved. The deployment configuration has been added without modifying any existing features.

**All 81 backend tests pass** with no regressions introduced.

---

## 2. Deployment Architecture

### Recommended Cloud Run Architecture

```
Flutter App ── HTTPS/TLS ──► Cloud Load Balancer ──► Cloud Run Service
                                                       │
                    ┌──────────────────────────────────┼──────────────────────────────┐
                    │                                  │                              │
                    ▼                                  ▼                              ▼
              Cloud SQL                          Secret Mgr                     Cloud Monitor
              PostgreSQL                         (SECRET_KEY,                   Logging
              (managed)                          DB creds)
```

### Key Design Decisions

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **Compute** | Cloud Run (fully managed) | Serverless, auto-scales to zero, pay-per-use |
| **Database** | Cloud SQL PostgreSQL (managed) | Persistent, backups, failover — containers are ephemeral |
| **Secrets** | Secret Manager | Never commit credentials; inject at runtime |
| **Container Registry** | Artifact Registry | Private Docker image storage in GCP |
| **Ollama/LLM** | Disabled by default | Cloud Run is CPU-only; Ollama needs GPU. Fallback responses preserved |
| **CORS** | Web origins only | Native Android/iOS apps don't send Origin headers — JWT auth only |

---

## 3. Files Changed / Created

### Modified Files

| File | Change | Reason |
|------|--------|--------|
| `backend/Dockerfile` | Port 8000 → 8080; workers 4 → 1; uses `${PORT:-8080}` | Cloud Run requires `$PORT` env var; single worker for CPU-constrained instances |
| `backend/.env.example` | Cloud SQL connection string format; `OLLAMA_BASE_URL=` empty; production defaults; CORS documentation | Production-ready template without exposing credentials |
| `backend/app/core/config.py` | `ollama_base_url` default `""`; added `ollama_enabled` property; `allowed_origins` default `""` | Ollama disabled by default in production; CORS empty by default |
| `backend/app/services/llm_service.py` | Added early `OLLAMA_DISABLED` check before circuit breaker | Fail fast when Ollama is disabled; triggers graceful rule-based fallback |
| `mobile/lib/core/utils/app_constants.dart` | `apiBaseUrl` uses `String.fromEnvironment('API_BASE_URL')` | Flutter build can override API URL via `--dart-define` |

### Created Files

| File | Purpose |
|------|---------|
| `cloudbuild.yaml` | Cloud Build pipeline: builds Docker image, pushes to Artifact Registry, deploys to Cloud Run |
| `.gcloudignore` | Excludes `.env`, `venv`, `__pycache__`, build artifacts, test data from Cloud Build upload |
| `CLOUD_RUN_READINESS_REPORT.md` | This document — readiness assessment and deployment guide |

---

## 4. Cloud Run Configuration Details

### Dockerfile (`backend/Dockerfile`)

```dockerfile
EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "${PORT:-8080}", "--workers", "1"]
```

- **Port 8080**: Cloud Run standard port (injects `$PORT` automatically)
- **Single worker**: Cloud Run instances are CPU-constrained; 1 worker is optimal
- **Non-root user**: `nutrilens` user for security
- **No `--reload`**: Production mode only

### Cloud Build (`cloudbuild.yaml`)

- Builds Docker image from `./backend`
- Pushes to Artifact Registry: `asia-south1-docker.pkg.dev/PROJECT_ID/REPO_NAME/SERVICE_NAME`
- Deploys to Cloud Run with `--allow-unauthenticated` (API is JWT-protected)
- Injects secrets from Secret Manager

### `.gcloudignore`

Excludes: `.env`, `.venv/`, `__pycache__/`, `*.pyc`, `test.db`, `.coverage`, `htmlcov/`, `backend/data/images/`, Flutter `android/` and `build/`, IDE folders, OS files.

---

## 5. Security Review

### ✅ Already Implemented (No Changes Needed)

| Security Feature | Implementation |
|-----------------|----------------|
| **HTTPS/TLS** | Automatic via Cloud Run managed certificates |
| **JWT Authentication** | bcrypt password hashing, access + refresh tokens, python-jose |
| **Rate Limiting** | Token bucket per IP (auth: 5/min, API: 30/min) |
| **Security Headers** | HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy |
| **Request Size Limit** | 10 MB maximum |
| **SQL Injection Prevention** | SQLAlchemy ORM with parameterized queries |
| **Non-root Container** | `nutrilens` user in Docker |

### ⚠️ To Configure Before Production

| Item | Action |
|------|--------|
| **SECRET_KEY** | Generate with `python -c "import secrets; print(secrets.token_urlsafe(32))"`; store in Secret Manager |
| **DATABASE_URL** | Store Cloud SQL connection string in Secret Manager |
| **ALLOWED_ORIGINS** | Add your Flutter web domain; native Android/iOS apps should NOT be listed |
| **CORS** | Cloud Run handles CORS preflight; configure `ALLOWED_ORIGINS` env var |

### Authentication & JWT

| Aspect | Status |
|--------|--------|
| **Password Hashing** | bcrypt (verified in `security.py`) |
| **Access Token** | JWT with expiry (configurable, default 60 min) |
| **Refresh Token** | JWT with expiry (configurable, default 30 days) |
| **Token Validation** | `decode_access_token()` raises `JWTError` on invalid/expired |
| **Route Protection** | All sensitive routes require `CurrentUserId` dependency |

### CORS Configuration by Client Type

| Client Type | Sends Origin Header? | Listed in `ALLOWED_ORIGINS`? | Auth Method |
|-------------|---------------------|------------------------------|-------------|
| Flutter Web | Yes | ✅ Yes | JWT |
| Admin Dashboard | Yes | ✅ Yes | JWT |
| Android Native | No | ❌ No | JWT only |
| iOS Native | No | ❌ No | JWT only |

> Native mobile apps authenticate via JWT in the `Authorization` header and do not participate in CORS preflight.

---

## 6. Cost Breakdown — Mumbai Region (`asia-south1`)

### Free Tier Eligible Services

| Service | Free Tier | Notes |
|---------|-----------|-------|
| Cloud Run | 2 million requests/month, 360,000 GB-seconds memory, 180,000 vCPU-seconds | Sufficient for early-stage startup |
| Secret Manager | 6,000 access operations/month | More than enough |
| Cloud Logging | 50 GB/month ingest | Sufficient |
| Cloud Monitoring | Basic metrics | Free |

### Continuously Billed Services (Estimated Monthly)

| Service | Configuration | Est. Cost (INR) | Est. Cost (USD) |
|---------|--------------|-----------------|-----------------|
| **Cloud SQL (PostgreSQL)** | db-f1-micro (1 vCPU, 614 MB RAM), 100 GB SSD, Mumbai region | ~₹1,200–₹1,800 | ~$14–$22 |
| **Artifact Registry** | Storage ~1-2 GB | ~₹20–₹40 | ~$0.25–$0.50 |
| **Cloud Load Balancing** | Included with Cloud Run | ₹0 | $0 |
| **Cloud Run (beyond free tier)** | Additional requests after free tier | Variable | Variable |

### Estimated Total Monthly Cost: **₹1,250–₹1,900 (~$15–$23)**

> **Note:** These are estimates based on public GCP pricing as of December 2025. Actual costs may vary. Use the [GCP Pricing Calculator](https://cloud.google.com/products/calculator) for precise quotes.

### Cost Optimization Tips

1. **Cloud Run scales to zero** — You only pay when requests are served
2. **Cloud SQL db-f1-micro** is the smallest instance; upgrade only when needed
3. **Set Cloud Run max instances** to prevent runaway costs during traffic spikes
4. **Use Cloud SQL storage auto-resize** to avoid over-provisioning

---

## 7. Health Checks & Monitoring

### Health Endpoint

`GET /api/v1/health` returns component-level status:

```json
{
  "data": {
    "status": "ok",
    "version": "0.1.0",
    "database": "ok",
    "components": {
      "database": {"status": "ok"},
      "ollama": {"status": "unavailable"},
      "circuit_breaker": {"status": "ok"},
      "disk": {"status": "ok"},
      "memory": {"status": "ok"}
    }
  }
}
```

- **Database**: Checks `SELECT 1` connectivity
- **Ollama**: Reports `unavailable` if not configured (graceful fallback)
- **Circuit Breaker**: Reports state (closed/open/half-open)
- **Disk/Memory**: Reports critical/warning/ok based on thresholds

### Metrics Endpoint

`GET /metrics` returns Prometheus-formatted metrics:
- `nutrilens_http_requests_total` — request count by method/endpoint/status
- `nutrilens_http_request_duration_seconds` — request latency histogram
- `nutrilens_db_queries_total` — database query count
- `nutrilens_db_query_duration_seconds` — query latency
- `nutrilens_db_query_slow_total` — slow query counter (>0.5s)
- `nutrilens_ollama_requests_total` — LLM request count by status
- `nutrilens_circuit_breaker_state` — circuit breaker state gauge

### Structured Logging

JSON-formatted logs in production with `request_id`, `method`, `path`, `status_code`, `duration_ms` fields.

---

## 8. Remaining Deployment Requirements

### Before Creating Any Cloud Resources

| # | Task | Description |
|---|------|-------------|
| 1 | **Create GCP Project** | Create a new project in Google Cloud Console |
| 2 | **Enable APIs** | Enable Cloud Run, Cloud SQL, Artifact Registry, Secret Manager, Cloud Build APIs |
| 3 | **Create Artifact Registry** | `gcloud artifacts repositories create nutrilens-backend --repository-format=docker --location=asia-south1` |
| 4 | **Create Cloud SQL Instance** | PostgreSQL 17, db-f1-micro, Mumbai region, private IP recommended |
| 5 | **Create Secret Manager Secrets** | `nutrilens-db-url` and `nutrilens-secret-key` |
| 6 | **Configure `ALLOWED_ORIGINS`** | Add your Flutter web domain (if applicable) |
| 7 | **Build & Push Image** | Use `cloudbuild.yaml` or `gcloud builds submit` |
| 8 | **Deploy to Cloud Run** | Use `gcloud run deploy` with secret references |
| 9 | **Update Flutter API URL** | `flutter build apk --dart-define=API_BASE_URL=https://your-service-url` |
| 10 | **Test End-to-End** | Verify `/api/v1/health`, authentication, scan workflow |

### Optional (Post-Launch)

| # | Task | Description |
|---|------|-------------|
| 11 | **Ollama on Compute Engine** | If LLM explanations needed, deploy Ollama on a separate VM with GPU |
| 12 | **Cloud Scheduler** | For periodic tasks (e.g., database cleanup, report generation) |
| 13 | **Cloud Armor** | DDoS protection and WAF rules |
| 14 | **Custom Domain** | Map `api.nutrilens.ai` to Cloud Run service |

---

## 9. Step-by-Step Deployment Instructions (Beginner-Friendly)

### Prerequisites

- Google Cloud account with billing enabled
- `gcloud` CLI installed and authenticated
- Docker installed locally
- Your Flutter app ready to connect to the API

### Step 1: Set Up GCP Project

```bash
# Set your project ID
export PROJECT_ID="nutrilens-ai-2025"

# Create project in Cloud Console first, then set default
gcloud config set project $PROJECT_ID

# Enable required APIs
gcloud services enable run.googleapis.com \
  sqladmin.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com \
  cloudbuild.googleapis.com \
  cloudresourcemanager.googleapis.com
```

### Step 2: Create Artifact Registry

```bash
gcloud artifacts repositories create nutrilens-backend \
  --repository-format=docker \
  --location=asia-south1 \
  --description="NutriLens backend Docker images"
```

### Step 3: Create Cloud SQL PostgreSQL Instance

```bash
gcloud sql instances create nutrilens-db \
  --database-version=POSTGRES_17 \
  --tier=db-f1-micro \
  --region=asia-south1 \
  --storage-size=100GB \
  --storage-type=SSD \
  --root-password=CHANGE_ME_STRONG_PASSWORD

gcloud sql databases create nutrilens --instance=nutrilens-db

gcloud sql users create nutrilens_user \
  --instance=nutrilens-db \
  --password=CHANGE_ME_STRONG_PASSWORD

gcloud sql instances describe nutrilens-db --format="value(connectionName)"
```

### Step 4: Create Secret Manager Secrets

```bash
SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")

echo "postgresql://nutrilens_user:CHANGE_ME_STRONG_PASSWORD@/nutrilens?host=/cloudsql/PROJECT_ID:asia-south1:nutrilens-db" | \
  gcloud secrets create nutrilens-db-url --data-file=-

echo -n "$SECRET_KEY" | gcloud secrets create nutrilens-secret-key --data-file=-

gcloud secrets add-iam-policy-binding nutrilens-db-url \
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"

gcloud secrets add-iam-policy-binding nutrilens-secret-key \
  --member="serviceAccount:nutrilens-sa@PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"
```

### Step 5: Build and Deploy

```bash
gcloud auth configure-docker asia-south1-docker.pkg.dev

gcloud builds submit --config cloudbuild.yaml \
  --substitutions=_PROJECT_ID=$PROJECT_ID,_REGION=asia-south1
```

### Step 6: Get Your Service URL

```bash
gcloud run services describe nutrilens-backend --region asia-south1 --format="value(status.url)"
```

### Step 7: Verify Deployment

```bash
curl https://your-service-url/run.app/api/v1/health
curl https://your-service-url/run.app/metrics | head -20
```

### Step 8: Build Flutter App with Production API URL

```bash
cd C:/NutriLens/mobile

flutter build apk --release \
  --dart-define=API_BASE_URL=https://your-service-url/run.app
```

---

## 10. Cost Control Summary

| Strategy | Implementation |
|----------|---------------|
| **Auto-scale to zero** | Cloud Run scales down to 0 instances when no traffic |
| **Max instances cap** | `--max-instances 10` prevents runaway costs |
| **Smallest Cloud SQL** | `db-f1-micro` is the cheapest managed PostgreSQL option |
| **Ollama disabled** | No GPU VM needed; fallback responses work without LLM |
| **Free tiers** | Cloud Run, Secret Manager, Cloud Logging all have generous free tiers |

---

## 11. What Was NOT Changed

- ✅ All existing API routes preserved
- ✅ All existing business logic (scoring, personalization, recommendations, OCR, nutrition parsing) unchanged
- ✅ All existing database models and migrations preserved
- ✅ All existing authentication (JWT, bcrypt) unchanged
- ✅ All 81 existing tests still pass
- ✅ No database deletions or modifications
- ✅ No credentials committed to GitHub
- ✅ No cloud resources created yet

---

## 12. Next Steps (Your Approval Required)

Before creating any cloud resources:

1. **Review this report** — confirm the architecture meets your needs
2. **Create GCP project** — only when you're ready to spend
3. **Run `gcloud auth login`** — authenticate your local gcloud CLI
4. **Follow Steps 1-10 above** — deploy incrementally

**No cloud resources have been created yet.** No costs will be incurred until you create a GCP project and deploy.

---

**Repository:** https://github.com/Harryrocks19/NutriLens.git  
**Branch:** master