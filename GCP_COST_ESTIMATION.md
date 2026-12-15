# GCP Cost Estimation — NutriLens AI

**Target Region:** Mumbai (`asia-south1`)  
**Currency:** INR (Indian Rupees)  
**Status:** Estimates based on public GCP pricing as of December 2025  

---

## Free Tier Eligible Services

| Service | Free Tier | Sufficient For |
|---------|-----------|----------------|
| Cloud Run | 2M requests/month, 360K GB-seconds memory, 180K vCPU-seconds | ~50K–100K requests/month |
| Secret Manager | 6,000 access operations/month | More than enough |
| Cloud Logging | 50 GB/month ingest | Sufficient |
| Cloud Monitoring | Basic metrics/dashboard | Sufficient |
| Artifact Registry | First 500 MB storage | Sufficient for 1-2 images |

---

## Continuously Billed Services (Estimated Monthly INR)

### Development Environment

| Service | Configuration | Est. Cost |
|---------|--------------|-----------|
| Cloud Run | 1 vCPU, 512Mi, minimal usage | ₹0–₹400 |
| Cloud SQL | db-f1-micro, 614 MB RAM | ₹600–₹900 |
| Cloud SQL Storage | 100 GB SSD | ₹400–₹600 |
| Cloud SQL Backup | 7-day retention | ₹100–₹200 |
| Artifact Registry | ~1–2 GB storage | ₹20 |
| Cloud Networking | Egress to internet | ₹0–₹100 |
| **Total** | | **₹1,120–₹2,240** |

### Startup MVP (100–1,000 users)

| Service | Configuration | Est. Cost |
|---------|--------------|-----------|
| Cloud Run | 1 vCPU, 512Mi, ~50K requests/month | ₹400–₹800 |
| Cloud SQL | db-g1-small, 2 shared vCPU, 2 GB RAM | ~₹2,400–₹3,600 |
| Cloud SQL Storage | 100 GB SSD | ₹400–₹600 |
| Cloud SQL Backup | 7-day retention | ₹200–₹400 |
| Artifact Registry | ~1–2 GB storage | ₹20 |
| Cloud Networking | Egress to internet | ₹100–₹300 |
| **Total** | | **₹3,320–₹5,120** |

### Growing Startup (1,000–10,000 users)

| Service | Configuration | Est. Cost |
|---------|--------------|-----------|
| Cloud Run | 1 vCPU, 512Mi, ~200K requests/month | ₹800–₹1,500 |
| Cloud SQL | db-g1-medium, 2 dedicated vCPU, 4 GB RAM | ~₹6,000–₹9,000 |
| Cloud SQL Storage | 200 GB SSD | ₹800–₹1,200 |
| Cloud SQL Backup | 7-day retention | ₹400–₹800 |
| Artifact Registry | ~2–5 GB storage | ₹20–₹40 |
| Cloud Networking | Egress to internet | ₹300–₹800 |
| **Total** | | **₹8,620–₹13,740** |

---

## Cost Breakdown by Component

### Cloud Run

- Pricing: $0.00001333/vCPU-second, $0.00000250/GB-second
- Free tier: 2M requests/month, 360,000 GB-seconds memory, 180,000 vCPU-seconds
- Beta estimate: 50K requests/month × 512MiB × 0.5s average = ~₹400–₹800
- Scales to zero: pay only when requests served

### Cloud SQL db-g1-small (Beta)

- 2 shared vCPU, 2 GB RAM
- Instance cost: ~₹2,400–₹3,600/month
- Storage: 100 GB SSD at ~₹400–₹600/month
- Backup: 7-day retention at ~₹200–₹400/month

### Cloud SQL db-g1-medium (Growing Startup)

- 2 dedicated vCPU, 4 GB RAM
- Instance cost: ~₹6,000–₹9,000/month
- Storage: 200 GB SSD at ~₹800–₹1,200/month
- Backup: 7-day retention at ~₹400–₹800/month

### Artifact Registry

- Storage: ~₹20–₹40/month for 1–5 GB
- Operations: Free tier covers most usage

### Cloud Networking

- Egress to internet: First 100 GB/month free, then ~₹6–₹12 per GB
- Internal traffic within same region: Free

---

## Cost Confidence

| Estimate Type | Confidence | Notes |
|---------------|------------|-------|
| Cloud Run | High | Well-documented pricing, predictable usage |
| Cloud SQL | Medium | Depends on actual storage usage and backup retention |
| Artifact Registry | High | Minimal storage for 1-2 images |
| Networking | Low | Depends on actual data egress patterns |

---

## Recommended Contingency

Add **20%** to production estimates for unexpected usage spikes.

### Example: Beta with 20% Contingency

| Component | Base Estimate | With 20% Contingency |
|-----------|--------------|---------------------|
| Cloud Run | ₹400–₹800 | ₹480–₹960 |
| Cloud SQL | ₹2,400–₹3,600 | ₹2,880–₹4,320 |
| Storage + Backup | ₹600–₹1,000 | ₹720–₹1,200 |
| Networking + Registry | ₹120–₹320 | ₹144–₹384 |
| **Total** | **₹3,320–₹5,120** | **₹3,984–₹6,144** |

---

## What Is NOT Included

- Domain name registration
- Cloud Armor (DDoS protection)
- Cloud CDN
- Custom SSL certificates (managed certificates are free)
- Ollama/LLM inference (disabled by default; rule-based fallback used)
- Third-party API fees (SMS, email, payment gateways)

---

## Cost Optimization Tips

1. **Cloud Run scales to zero** — You pay only when requests are served
2. **Cloud SQL db-g1-small** is the smallest recommended for beta (db-f1-micro is too small for Python)
3. **Set max-instances** to prevent cost spikes during traffic spikes
4. **Use Cloud SQL storage auto-resize** to avoid over-provisioning
5. **Disable Ollama** — Rule-based fallback works without LLM (no GPU VM needed)
6. **Monitor costs daily** in Cloud Console during first month