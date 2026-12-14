# 🚀 NutriLens — Cloud Deployment Guide

Deploy NutriLens to the cloud and get a live URL for your backend API and mobile app.

## 📋 Overview

| Component | Tech | Deployment |
|-----------|------|------------|
| **Backend API** | FastAPI + Python 3.12 | Render.com / Railway / Fly.io |
| **Database** | PostgreSQL 17 | Managed (Render/Railway) |
| **OCR** | Tesseract OCR | Built into Docker image |
| **AI/LLM** | Ollama + llama3.2:3b | Separate service or disable |
| **Mobile App** | Flutter | APK / GitHub Releases |

---

## Option 1: Render.com (Recommended — Free Tier)

### Step 1: Push code to GitHub

```bash
cd C:/NutriLens
git add -A
git commit -m "Prepare for cloud deployment"
git push origin master
```

### Step 2: Create PostgreSQL Database on Render

1. Go to [Render Dashboard](https://dashboard.render.com/)
2. Click **"New +" → "PostgreSQL"**
3. Name: `nutrilens-db`, Plan: **Free**
4. Copy the **Internal Connection String**

### Step 3: Deploy Backend

1. Click **"New +" → "Web Service"**
2. Connect GitHub: `Harryrocks19/NutriLens`
3. Runtime: **Docker**, Dockerfile: `./backend/Dockerfile`
4. Add Environment Variables (see table below)
5. Click "Create Web Service"
6. Your URL: `https://nutrilens-backend.onrender.com`

| Key | Value |
|-----|-------|
| `DATABASE_URL` | From Step 2 |
| `SECRET_KEY` | `openssl rand -hex 32` |
| `ALGORITHM` | `HS256` |
| `DEBUG` | `false` |
| `APP_ENV` | `production` |

### Step 4: Verify

Visit: `https://nutrilens-backend.onrender.com/api/v1/health`

---

## Option 2: Railway.app

### Step 1: Install Railway CLI

```bash
npm i -g @railway/cli
railway login
```

### Step 2: Initialize and Deploy

```bash
cd C:/NutriLens
railway init
railway up
```

### Step 3: Add PostgreSQL

In Railway dashboard: **New → Database → Add PostgreSQL**

Copy the `DATABASE_URL` and add it to your service variables.

### Step 4: Set Environment Variables

- `DATABASE_URL` (from PostgreSQL service)
- `SECRET_KEY` (random string)
- `DEBUG=false`
- `APP_ENV=production`

Your URL: `https://nutrilens-backend.railway.app`

---

## Option 3: Fly.io

### Step 1: Install Fly CLI

```bash
# macOS
brew install flyctl

# Windows (PowerShell)
iwr https://fly.io/install.ps1 -useb | iex
```

### Step 2: Launch and Deploy

```bash
cd C:/NutriLens/backend
fly launch
fly deploy
```

Your URL: `https://nutrilens.fly.dev`

---

## 📱 Mobile App — Connect to Live Backend

```bash
cd C:/NutriLens/mobile

# Android APK
flutter build apk --dart-define=API_BASE_URL=https://nutrilens-backend.onrender.com

# iOS
flutter build ipa --dart-define=API_BASE_URL=https://nutrilens-backend.onrender.com
```

APK location: `build/app/outputs/flutter-apk/app-release.apk`

---

## 🐳 Option 4: Docker Compose Locally (Production Mode)

```bash
cd C:/NutriLens

# Copy env and edit values
cp backend/.env.example backend/.env
# Edit backend/.env with your real values

# Start all services
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f
```

Services available:
- **Backend API**: `http://localhost:8000`
- **Health**: `http://localhost:8000/api/v1/health`
- **Metrics**: `http://localhost:8000/metrics`
- **PostgreSQL**: `localhost:5433`
- **Ollama**: `localhost:11434`

---

## 🔐 Security Checklist for Production

- [ ] `SECRET_KEY` is a strong random string (64+ chars)
- [ ] `DEBUG=false`
- [ ] `APP_ENV=production`
- [ ] `ALLOWED_ORIGINS` only includes your actual frontend domains
- [ ] Database password is strong
- [ ] HTTPS is enabled (Render/Railway handle this automatically)
- [ ] Non-root user in Docker container ✅ (already configured)

---

## 📊 Monitoring Your Live App

| Endpoint | Purpose |
|----------|---------|
| `GET /api/v1/health` | Health check (database, disk, memory) |
| `GET /metrics` | Prometheus metrics |

---

## 🆘 Troubleshooting

| Issue | Solution |
|-------|----------|
| Backend fails to start | Check Render/Railway logs for env var errors |
| Database connection fails | Verify `DATABASE_URL` matches your managed DB |
| CORS errors in mobile | Add your frontend domain to `ALLOWED_ORIGINS` |
| Ollama unavailable | LLM features gracefully fall back — this is OK |

---

## 🎯 Quick Start (5 minutes)

```bash
# 1. Push to GitHub
git add -A && git commit -m "deploy" && git push origin master

# 2. Go to Render.com → Create PostgreSQL → nutrilens-db
# 3. Go to Render.com → Create Web Service → connect GitHub repo
# 4. Add env vars (DATABASE_URL, SECRET_KEY, DEBUG=false)
# 5. Wait ~2 minutes → get https://nutrilens-backend.onrender.com
# 6. Flutter: flutter build apk --dart-define=API_BASE_URL=https://nutrilens-backend.onrender.com
```

Your live API URL will be something like: **https://nutrilens-backend.onrender.com**

Confirm everything works:
`https://nutrilens-backend.onrender.com/api/v1/health`