# Production Rollback Plan — NutriLens AI

**Target Platform:** Google Cloud Run, Mumbai Region (`asia-south1`)  
**Status:** Pre-deployment preparation  
**Date:** 2025-12-15  

---

## Rollback Scenarios

| Scenario | Trigger | Rollback Method | RTO Target |
|----------|---------|-----------------|------------|
| Failed deployment | Cloud Run deploy fails | Traffic shift to previous revision | < 5 minutes |
| Application error | High error rate (>5%) | Traffic shift to previous revision | < 5 minutes |
| Database migration failure | Migration errors | Point-in-time recovery | < 1 hour |
| Security incident | Compromised credentials | Rotate secrets, redeploy | < 2 hours |
| Performance degradation | High latency/errors | Traffic shift or scale down | < 10 minutes |

---

## Cloud Run Revision Rollback

### List Available Revisions

```powershell
gcloud run services describe nutrilens-backend `
  --region=asia-south1 `
  --format="table(spec.template.revisionName, spec.template.createTime, status)"
```

### Rollback to Previous Revision

```powershell
# Shift 100% traffic to a specific previous revision
gcloud run services update-traffic nutrilens-backend `
  --region=asia-south1 `
  --to-revisions=nutrilens-backend-000001=100
```

### Canary Deployment (Gradual Rollback)

```powershell
# Split traffic between new and old revision
gcloud run services update-traffic nutrilens-backend `
  --region=asia-south1 `
  --to-revisions=nutrilens-backend-000002=80,nutrilens-backend-000001=20
```

### Verify Rollback

```powershell
# Check current traffic split
gcloud run services describe nutrilens-backend `
  --region=asia-south1 `
  --format="table(spec.traffic)"

# Health check
Invoke-RestMethod -Uri "https://nutrilens-backend-xxx.run.app/api/v1/health"
```

---

## Database Rollback (Point-in-Time Recovery)

### When to Use

- Failed migration
- Data corruption
- Accidental data deletion

### Procedure

```powershell
# Step 1: List available backups
gcloud sql backups list --instance=nutrilens-db

# Step 2: Identify recovery timestamp (before the incident)
# Note: Point-in-time recovery must be enabled on the instance

# Step 3: Restore to a new instance (via Cloud Console)
# 1. Go to Cloud SQL → Instances → nutrilens-db
# 2. Click "Backups" tab
# 3. Select backup or point-in-time
# 4. Click "Restore" → "Create new instance"
# 5. Note the new instance connection name

# Step 4: Update Secret Manager with new DATABASE_URL
$NEW_DB_URL = "postgresql://nutrilens_user:PASSWORD@/nutrilens?host=/cloudsql/NEW_PROJECT_ID:asia-south1:NEW_INSTANCE"
$NEW_DB_URL | Out-File -Encoding ASCII -FilePath ./db_url_secret.txt
gcloud secrets versions add nutrilens-db-url --data-file=./db_url_secret.txt
Remove-Item ./db_url_secret.txt

# Step 5: Redeploy Cloud Run to pick up new secret
gcloud builds submit --config cloudbuild.yaml `
  --substitutions=_PROJECT_ID=PROJECT_ID,_REGION=asia-south1
```

### RTO/RPO Targets

| Metric | Target |
|--------|--------|
| RTO (Recovery Time Objective) | < 1 hour |
| RPO (Recovery Point Objective) | < 15 minutes (with point-in-time recovery) |

---

## Secret Rotation Rollback

### When to Use

- JWT secret key compromised
- Database password compromised

### Procedure

```powershell
# Step 1: Create new secret version
$NEW_SECRET = [System.Web.Security.Membership]::GeneratePassword(32, 0)
$NEW_SECRET | Out-File -Encoding ASCII -FilePath ./jwt_secret.txt
gcloud secrets versions add nutrilens-secret-key --data-file=./jwt_secret.txt
Remove-Item ./jwt_secret.txt

# Step 2: Disable old secret version
gcloud secrets versions disable VERSION_NUMBER --secret=nutrilens-secret-key

# Step 3: Redeploy Cloud Run to pick up new secret
gcloud builds submit --config cloudbuild.yaml `
  --substitutions=_PROJECT_ID=PROJECT_ID,_REGION=asia-south1
```

---

## Emergency Shutdown

### When to Use

- Active security breach
- Data exfiltration suspected

### Procedure

```powershell
# Step 1: Scale Cloud Run to zero instances
gcloud run services update nutrilens-backend `
  --region=asia-south1 `
  --min-instances=0 `
  --max-instances=0

# Step 2: Revoke all active sessions
# Delete all entries from TokenBlocklist table
# (Requires direct database access or admin endpoint)

# Step 3: Rotate secrets immediately
# Follow Secret Rotation Rollback procedure above

# Step 4: Contact GCP support if needed
```

---

## Rollback Testing Checklist

- [ ] Test `gcloud run services update-traffic` on staging
- [ ] Verify health check passes after rollback
- [ ] Verify authentication works after rollback
- [ ] Verify database connectivity after rollback
- [ ] Document rollback time for each scenario
- [ ] Train team on rollback procedures

---

## Post-Rollback Actions

1. Investigate root cause of failure
2. Fix the issue in code
3. Test fix on staging
4. Deploy fix to production
5. Update documentation if needed
6. Update monitoring/alerting if needed
