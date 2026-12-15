# Production Security Checklist — NutriLens AI

**Target Platform:** Google Cloud Run, Mumbai Region (`asia-south1`)  
**Status:** Pre-deployment security audit  
**Date:** 2025-12-15  

---

## Critical (Must Fix Before Production)

| # | Check | Status | Details |
|---|-------|--------|---------|
| C1 | **SECRET_KEY** | ⚠️ Pending | Must be generated via `secrets.token_urlsafe(32)` and stored in Secret Manager. Never use default or test values. |
| C2 | **Database password** | ⚠️ Pending | Must be strong, unique, stored in Secret Manager. Never use `STRONG_PASSWORD` placeholder. |
| C3 | **Cloud SQL public IP** | ✅ Ready | Disabled (`--no-assign-ip`). Access via VPC connector only. |
| C4 | **Non-root container** | ✅ Ready | Dockerfile uses `nutrilens` non-root user. |
| C5 | **JWT algorithm** | ✅ Ready | HS256 with SECRET_KEY from Secret Manager. |
| C6 | **Password hashing** | ✅ Ready | bcrypt with salt. |
| C7 | **Token revocation** | ✅ Ready | JTI blocklist checked per-request (Phase 23). |
| C8 | **Rate limiting** | ✅ Ready | Token bucket per IP; auth endpoints stricter (5/min). |
| C9 | **Request size limit** | ✅ Ready | 10 MB maximum body size. |

## High (Should Fix Before Production)

| # | Check | Status | Details |
|---|-------|--------|---------|
| H1 | **CORS configuration** | ⚠️ Pending | `ALLOWED_ORIGINS` must be set to production web domains. Native mobile apps should NOT be listed (JWT auth only). |
| H2 | **Service accounts** | ⚠️ Pending | Create dedicated `nutrilens-sa` and `nutrilens-build-sa` with least-privilege roles. |
| H3 | **Connection pool** | ✅ Ready | `pool_size=5, max_overflow=5`, max-instances=5. Max 50 connections < db-g1-small ~95 limit. |
| H4 | **Secret Manager access** | ⚠️ Pending | Cloud Run SA needs `roles/secretmanager.secretAccessor` on specific secrets only. |
| H5 | **Health checks** | ✅ Ready | `--startup-probe`, `--readiness-probe`, `--liveness-probe` configured with correct syntax. |
| H6 | **Debug mode** | ✅ Ready | `DEBUG=false`, `APP_ENV=production`. Swagger/docs disabled in production. |

## Medium (Fix Within First Month)

| # | Check | Status | Details |
|---|-------|--------|---------|
| M1 | **Token blocklist cleanup** | ⚠️ Pending | Blocklist grows over time; implement periodic cleanup of expired JTI entries. |
| M2 | **Admin MFA** | ⚠️ Pending | No multi-factor authentication for admin accounts. Documented as post-launch improvement. |
| M3 | **Sensitive logging** | ⚠️ Pending | Review structured logs for PII before production. Ensure no passwords or tokens in log output. |
| M4 | **File upload validation** | ⚠️ Pending | 10 MB limit and image-only validation implemented; add malicious file scanning. |
| M5 | **Cloud SQL connection alerts** | ⚠️ Pending | Monitor `sql_database_connections` metric; alert when > 70% of limit. |

## Low (Fix Within First Quarter)

| # | Check | Status | Details |
|---|-------|--------|---------|
| L1 | **Min-instances** | ⚠️ Pending | Consider `--min-instances=1` to eliminate cold starts (adds ~₹1,500–₹2,500/month). |
| L2 | **Ollama on separate VM** | ⚠️ Pending | If LLM explanations needed, deploy Ollama on separate Compute Engine VM with GPU. |
| L3 | **Cloud Armor** | ⚠️ Pending | Consider DDoS protection and WAF rules after launch. |
| L4 | **Custom domain** | ⚠️ Pending | Map `api.nutrilens.ai` to Cloud Run service after launch. |

---

## Security Verification Commands

```powershell
# Verify no secrets in source code
grep -r "SECRET_KEY=" C:/NutriLens/backend/app/ --include="*.py" | grep -v "settings\." | grep -v "os.environ"

# Verify .env is not tracked
git ls-files C:/NutriLens/backend/.env

# Verify Dockerfile uses non-root user
grep "USER nutrilens" C:/NutriLens/backend/Dockerfile

# Verify Cloud Run service account
grep "service-account" C:/NutriLens/cloudbuild.yaml

# Verify health check probes
grep "startup-probe\|readiness-probe\|liveness-probe" C:/NutriLens/cloudbuild.yaml
```

---

## Sign-Off

| Area | Reviewer | Status | Date |
|------|----------|--------|------|
| Authentication & JWT | Security Lead | ✅ Ready | 2025-12-15 |
| Database Security | DBA | ✅ Ready | 2025-12-15 |
| Container Security | DevOps | ✅ Ready | 2025-12-15 |
| Network Security | Security Lead | ⚠️ Pending CORS config | 2025-12-15 |
