# NutriLens — Workspace Audit
**Date:** 2025-08-01  
**Auditor:** Amazon Q (Lead Engineer — Phase 0)  
**Status:** Pre-development. No application code exists yet.

---

## 1. Documentation Discovered

All specification documents are PDF/DOCX files located at the workspace root.

| File | Document |
|------|----------|
| `NutriLens_Project_Blueprint_v1.pdf` | Project Blueprint |
| `NutriLens_Detailed_PRD_v1.0.pdf` | Product Requirements Document (PRD) |
| `NutriLens_UI_UX_Design_Specification_v1.0.pdf` | UI/UX Design Specification |
| `NutriLens_System_Architecture_AI_Specification_v1.0.pdf` | System Architecture & AI Specification |
| `NutriLens_Database_Data_Model_Specification_v1.0.pdf` | Database & Data Model Specification |
| `NutriLens_API_Specification_v1.0.pdf` | API Specification |
| `NutriLens_AI_ML_Scoring_Specification_v1.0.pdf` | AI/ML & Scoring Specification |
| `NutriLens_Dataset_Data_Sources_Research_Plan_v1.0.pdf` | Dataset & Data Sources Research Plan |
| `RoadMap.docx` | Development Roadmap |

All 9 documents are present. No documents are missing from the expected specification set.

---

## 2. Current Workspace Structure

```
NutriLens/
├── NutriLens_AI_ML_Scoring_Specification_v1.0.pdf
├── NutriLens_API_Specification_v1.0.pdf
├── NutriLens_Database_Data_Model_Specification_v1.0.pdf
├── NutriLens_Dataset_Data_Sources_Research_Plan_v1.0.pdf
├── NutriLens_Detailed_PRD_v1.0.pdf
├── NutriLens_Project_Blueprint_v1.pdf
├── NutriLens_System_Architecture_AI_Specification_v1.0.pdf
├── NutriLens_UI_UX_Design_Specification_v1.0.pdf
├── RoadMap.docx
└── docs/
    └── development/
        └── WORKSPACE_AUDIT.md   ← this file
```

No application code, configuration files, Flutter project, Python project, Docker files, or Git repository exists yet.

---

## 3. Installed Technologies

### Flutter / Dart
| Tool | Version | Status |
|------|---------|--------|
| Flutter | 3.41.7 (stable channel) | ✅ Installed |
| Dart SDK | 3.11.5 | ✅ Installed (bundled with Flutter) |
| DevTools | 2.54.2 | ✅ Installed |
| Flutter path | `C:\flutter` | ✅ |

Note: A newer Flutter version is available. `flutter upgrade` can be run before Phase 1 begins.

### Android Toolchain
| Component | Detail | Status |
|-----------|--------|--------|
| Android SDK | v36.1.0 at `C:\Android\sdk` | ✅ Installed |
| Android Platform | android-36.1 | ✅ |
| Build Tools | 36.1.0 | ✅ |
| Android Emulator | v36.5.10.0 | ✅ Installed |
| AVD (Pixel 6) | `~/.android/avd/Pixel_6.avd` | ✅ Configured |
| adb | `C:\Android\sdk\platform-tools\adb.exe` | ✅ Present (not on PATH) |
| Android Licenses | Accepted | ✅ |
| Java (JDK) | OpenJDK 21.0.10 (Android Studio bundled) | ✅ |

Note: `adb` and `emulator` binaries exist but `C:\Android\sdk\platform-tools` and `C:\Android\sdk\emulator` are not on the system PATH. This must be fixed before running the emulator from the terminal.

### Python / Backend
| Tool | Version | Status |
|------|---------|--------|
| Python | 3.12.10 | ✅ Installed |
| pip | 26.1.1 | ✅ Installed |
| FastAPI | Not installed yet | ⚠️ Needs install |
| SQLAlchemy | Not installed yet | ⚠️ Needs install |
| Alembic | Not installed yet | ⚠️ Needs install |
| Uvicorn | Not installed yet | ⚠️ Needs install |

### Database
| Tool | Version | Status |
|------|---------|--------|
| PostgreSQL | 18 at `C:\Program Files\PostgreSQL\18` | ✅ Installed |
| psql CLI | `C:\Program Files\PostgreSQL\18\bin\psql.exe` | ✅ Present (not on PATH) |

Note: PostgreSQL 18 binary directory is not on the system PATH. Must be added before CLI use.

### Docker
| Tool | Version | Status |
|------|---------|--------|
| Docker | 29.4.0 | ✅ Installed |
| Docker Compose | v5.1.1 | ✅ Installed |

### Version Control
| Tool | Version | Status |
|------|---------|--------|
| Git | 2.55.0.windows.1 | ✅ Installed |

Note: No Git repository has been initialised in the workspace yet (`git init` not run).

### AI / LLM
| Tool | Version | Status |
|------|---------|--------|
| Ollama | 0.32.6 | ✅ Installed |
| llama3.2:3b | 2.0 GB (pulled 13 hours ago) | ✅ Model available |

### Missing / Not Applicable
| Tool | Status | Notes |
|------|--------|-------|
| Visual Studio (C++ workload) | ❌ Not installed | Only needed for Windows desktop target — not required for Android |
| Android system images (SDK folder) | ⚠️ Not in `C:\Android\sdk\system-images` | AVD exists; image may be stored elsewhere or embedded in AVD |
| Python virtual environment | ❌ Not created | Must be created in Phase 1 |
| PostgreSQL on PATH | ❌ Not on PATH | Binary exists; PATH entry needed |
| adb / emulator on PATH | ❌ Not on PATH | Binaries exist; PATH entries needed |

---

## 4. Missing Dependencies

### Must Fix Before Phase 1 Starts
1. **Add to system PATH:**
   - `C:\Android\sdk\platform-tools` (for `adb`)
   - `C:\Android\sdk\emulator` (for `emulator`)
   - `C:\Program Files\PostgreSQL\18\bin` (for `psql`, `pg_dump`)

2. **Initialise Git repository:**
   ```
   git init
   git add .
   git commit -m "chore: initial commit — specs and audit"
   ```

3. **Create Python virtual environment and install backend dependencies:**
   ```
   python -m venv backend/.venv
   pip install fastapi uvicorn sqlalchemy alembic psycopg2-binary python-multipart pillow pytesseract
   ```

4. **Verify AVD system image** — confirm Pixel 6 AVD boots correctly in Android Studio or via `emulator -avd Pixel_6`.

### Nice to Have Before Phase 1
- `flutter upgrade` to latest stable
- Pull a larger Ollama model if grounded LLM explanations require more capability than llama3.2:3b (e.g. `llama3.1:8b`)
- Install `pgAdmin` or `DBeaver` for database inspection during development

---

## 5. Existing Code

**None.** The workspace contains only specification documents. There is no:
- Flutter/Dart project
- Python/FastAPI project
- Docker Compose file
- `.gitignore`
- `pubspec.yaml`
- `requirements.txt`
- Any source file of any kind

Everything must be built from scratch.

---

## 6. Architecture Understanding

Derived from the specification documents present in the workspace.

### Application Type
Android-only mobile application (Flutter). No iOS, no web.

### High-Level Architecture
```
┌─────────────────────────────────────┐
│         Android Device              │
│   Flutter App (Dart)                │
│   - Camera / Gallery input          │
│   - OCR trigger                     │
│   - Nutrition display & scoring     │
│   - User profile & history          │
└────────────────┬────────────────────┘
                 │ HTTPS / REST
┌────────────────▼────────────────────┐
│         FastAPI Backend             │
│   (Python 3.12, Uvicorn)            │
│   - Auth endpoints                  │
│   - OCR processing                  │
│   - Nutrition scoring engine        │
│   - LLM explanation layer           │
│   - User & history management       │
└──────┬──────────────┬───────────────┘
       │              │
┌──────▼──────┐  ┌────▼──────────────┐
│ PostgreSQL  │  │ Ollama (local LLM) │
│ (via Docker)│  │ llama3.2:3b        │
│ SQLAlchemy  │  │ Grounded explain.  │
│ Alembic     │  └────────────────────┘
└─────────────┘
```

### Key Functional Modules
1. **OCR Pipeline** — Camera/gallery → image preprocessing → OCR (Tesseract or cloud) → structured nutrition data extraction
2. **Nutrition Scoring Engine** — Parsed nutrients scored against user profile (age, weight, goals, dietary restrictions)
3. **LLM Explanation Layer** — Grounded prompts to Ollama; explains scores in plain language; no hallucination of nutrition facts
4. **User Profile & History** — Persistent scan history, goal tracking, trend analysis
5. **Auth** — JWT-based authentication

### Data Flow
```
Image → OCR → Parsed Nutrients → Scoring Engine → Score + Breakdown
                                                         ↓
                                              LLM Explanation (grounded)
                                                         ↓
                                              Response to Flutter App
```

---

## 7. Risks

| Risk | Severity | Notes |
|------|----------|-------|
| OCR accuracy on real-world food labels | High | Labels vary in font, layout, lighting, language. Preprocessing quality is critical. |
| llama3.2:3b capability for explanations | Medium | 3B parameter model may produce shallow explanations. May need 8B model. |
| Nutrition database completeness | Medium | Dataset spec exists but data sourcing/licensing not yet confirmed. |
| PATH not configured for adb/psql | Medium | Will block terminal-based development workflow until fixed. |
| No Git history | Low | All spec work is unversioned. Should be committed immediately. |
| PostgreSQL not in Docker yet | Low | Installed natively; Docker Compose will manage it for consistent dev/prod parity. |
| Visual Studio missing | Low | Not needed for Android target. Only relevant if Windows desktop is ever added. |
| Flutter upgrade pending | Low | 3.41.7 is stable and functional; upgrade is optional before Phase 1. |

---

## 8. Proposed Repository Structure

```
NutriLens/
├── .gitignore
├── README.md
├── docker-compose.yml
│
├── docs/
│   ├── development/
│   │   └── WORKSPACE_AUDIT.md
│   └── specs/                        ← move PDFs here (optional)
│
├── mobile/                           ← Flutter Android app
│   ├── pubspec.yaml
│   ├── android/
│   ├── lib/
│   │   ├── main.dart
│   │   ├── core/
│   │   │   ├── api/                  ← HTTP client, endpoints
│   │   │   ├── models/               ← Dart data models
│   │   │   └── theme/
│   │   ├── features/
│   │   │   ├── auth/
│   │   │   ├── scan/                 ← camera + OCR trigger
│   │   │   ├── results/              ← score display + LLM explanation
│   │   │   ├── history/
│   │   │   └── profile/
│   │   └── shared/
│   │       └── widgets/
│   └── test/
│
├── backend/                          ← Python FastAPI
│   ├── requirements.txt
│   ├── .env.example
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   └── security.py
│   │   ├── models/                   ← SQLAlchemy ORM models
│   │   ├── schemas/                  ← Pydantic schemas
│   │   ├── routers/
│   │   │   ├── auth.py
│   │   │   ├── scan.py
│   │   │   ├── nutrition.py
│   │   │   └── user.py
│   │   ├── services/
│   │   │   ├── ocr_service.py
│   │   │   ├── scoring_service.py
│   │   │   └── llm_service.py
│   │   └── data/                     ← nutrition reference datasets
│   └── tests/
│
└── infra/                            ← Docker / deployment
    ├── docker-compose.yml
    ├── Dockerfile.backend
    └── postgres/
        └── init.sql
```

---

## 9. Development Phases

| Phase | Name | Scope |
|-------|------|-------|
| 0 | Workspace Audit | ✅ Complete — this document |
| 1 | Project Scaffolding | Git init, Flutter project, FastAPI skeleton, Docker Compose, DB migrations baseline, CI skeleton |
| 2 | Auth & User Profile | JWT auth endpoints, user model, Flutter login/register screens |
| 3 | OCR Pipeline | Image capture, preprocessing, Tesseract OCR, nutrition label parser |
| 4 | Nutrition Scoring Engine | Scoring logic per spec, user-profile-aware, nutrient breakdown |
| 5 | LLM Explanation Layer | Ollama integration, grounded prompt templates, explanation API |
| 6 | Flutter Results UI | Score display, nutrient breakdown cards, LLM explanation screen |
| 7 | History & Trends | Scan history persistence, trend charts, Flutter history screen |
| 8 | Polish & Testing | Unit tests, integration tests, UI polish, error handling |
| 9 | Deployment Prep | Docker production config, environment hardening, README |

---

## 10. Recommended Phase 1 Actions

Phase 1 is **Project Scaffolding**. Complete these steps in order:

1. **Fix PATH** — Add `C:\Android\sdk\platform-tools`, `C:\Android\sdk\emulator`, and `C:\Program Files\PostgreSQL\18\bin` to Windows system PATH.

2. **Initialise Git** — Run `git init`, create `.gitignore` (Flutter + Python + Docker), make initial commit.

3. **Create Flutter project** — `flutter create --org com.nutrilens --platforms android mobile` inside the workspace root.

4. **Create FastAPI skeleton** — `backend/` directory with `requirements.txt`, `app/main.py`, `core/config.py`, `core/database.py`.

5. **Create Docker Compose** — Services: `db` (PostgreSQL 18), `backend` (FastAPI). Mount volumes for data persistence.

6. **Initialise Alembic** — `alembic init alembic` inside `backend/`, configure to point at the Dockerised PostgreSQL instance.

7. **Create baseline DB migration** — Empty initial migration to confirm Alembic + SQLAlchemy + PostgreSQL pipeline works end-to-end.

8. **Verify emulator** — Boot Pixel 6 AVD, run `flutter run` targeting the emulator to confirm the Flutter → Android toolchain is fully operational.

9. **Commit scaffold** — All scaffolding committed with a clean `git log`.

---

*Audit complete. Awaiting instruction to proceed to Phase 1.*
