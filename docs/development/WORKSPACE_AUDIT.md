# NutriLens — Phase 1: Workspace Audit

**Date:** 2026-10-07
**Phase:** 1 of 22 — Workspace Audit
**Status:** ✅ Complete
**Mode of work:** Read-only inspection + verification. Two real bugs found during verification were fixed (see §7). No feature work was started.

---

## 1. What Phase 1 required

Phase 1 is an **audit**, not a build step. The goal is to understand exactly what already exists in the workspace before writing new code. Specifically:

- Find and read every planning/specification document.
- Inventory the development environment (tools, versions, services).
- Determine the **real** state of any existing code — not what the reports claim, but what actually runs.
- Run the existing tests and imports to confirm the code works.
- Fix any bugs discovered **before** declaring the phase complete.
- Record findings so the student can understand the project.

> **Important:** The workspace already contained two earlier development reports (`PHASE_1_REPORT.md`, `PHASE_2_REPORT.md`) and a `PROGRESS_REPORT.md`. They disagreed with each other about phase numbering and contained at least one claim (tests passing) that was **no longer true**. This audit verifies reality instead of trusting those documents. See §10.

---

## 2. Specification documents inventory

All 9 planning documents are present in `docs/specs/`.

| Document | Format | Readable by editor tool? |
|----------|--------|--------------------------|
| `NutriLens_Project_Blueprint_v1.pdf` | PDF | ⚠️ No (see note) |
| `NutriLens_Detailed_PRD_v1.0.pdf` | PDF | ✅ Yes |
| `NutriLens_UI_UX_Design_Specification_v1.0.pdf` | PDF | ⚠️ No |
| `NutriLens_System_Architecture_AI_Specification_v1.0.pdf` | PDF | ⚠️ No |
| `NutriLens_Database_Data_Model_Specification_v1.0.pdf` | PDF | ✅ Yes |
| `NutriLens_API_Specification_v1.0.pdf` | PDF | ⚠️ No |
| `NutriLens_AI_ML_Scoring_Specification_v1.0.pdf` | PDF | ⚠️ No |
| `NutriLens_Dataset_Data_Sources_Research_Plan_v1.0.pdf` | PDF | ⚠️ No |
| `RoadMap.docx` | DOCX | ✅ Yes |

**Note on "⚠️ No":** these PDFs are **not corrupt**. A strict PDF parser (used by the editor) rejects them with `bad XRef entry`, but the open-source tool `pdftotext` (poppler) reads all of them perfectly. To make every specification readable by tooling in future phases, plain-text copies have been generated into **`docs/specs/_extracted/`** (see Decision 11 in `DECISIONS.md`).

**Duplicate copies:** the same 7 PDFs also exist loose at the repository root. They are staged in git as "new" additions but duplicate `docs/specs/`. This is untidy and should be resolved (keep `docs/specs/`, remove the root copies) — recommended for Phase 2.

---

## 3. Environment inventory (verified)

| Tool | Version found | Notes |
|------|---------------|-------|
| Flutter | 3.41.7 (stable) | ✅ Works |
| Dart | 3.11.5 | ✅ Bundled with Flutter |
| Python (system) | 3.13.5 | Used to run helper scripts |
| Python (backend venv) | 3.12.10 | ✅ `backend/.venv` — matches spec; use this one |
| Docker | 29.4.0 | ✅ Running |
| Docker Compose | v5.1.1 | ✅ |
| Git | 2.55.0.windows.1 | ✅ Repo initialised, branch `master` |
| pdftotext (poppler) | present (`/ucrt64/bin`) | ✅ Used to read the PDFs |
| PostgreSQL | 17 (in Docker) | ✅ Healthy |

The backend virtual environment (`backend/.venv`) targets **Python 3.12**, which matches the specification. The system-wide Python is 3.13.5 — do not use it for backend work; always use the venv.

---

## 4. Actual repository state

### 4.1 Git history (5 commits)

```
75fa419 docs: add Phase 2 report
56da244 feat: Phase 2 — Flutter Android foundation, Material 3 theme, navigation, all screens
2bb9044 docs: add Phase 1 report
932b9df feat: Phase 1 — monorepo foundation, Flutter scaffold, FastAPI skeleton, Docker Compose, Alembic
c9b3a94 chore: initial commit — specs, audit, and gitignore
```

### 4.2 Large body of UNCOMMITTED work

This is the most important finding. A significant amount of code exists **only in the working tree** and has **never been committed**:

- **Backend (uncommitted):** `models/analysis.py`, `models/ingredient.py`, `models/nutrition.py`, `models/preferences.py`, `models/product.py`, `models/user_goals.py`, `models/base.py`, plus edits to `user.py`, `scan.py`, `__init__.py`; `repositories/` (user, scan); `routers/` (auth, health, scan, user); `services/` (auth, user, scan); `schemas/` (auth, user, scan, common); `core/` (dependencies, exceptions, logging, responses); Alembic migration `6e4f4c549048_create_full_schema_v1.py`.
- **Mobile (uncommitted):** `core/api/api_client.dart`, `auth_repository.dart`, `user_repository.dart`; `features/auth/login_screen.dart`, `register_screen.dart`; edits to `providers.dart`, `router.dart`, `app_constants.dart`, and several screens.

This work is real and functional (verified below) but it is one `git checkout` away from being lost, and it has not been reviewed against the specification as a committed milestone.

---

## 5. What works — verified by running it

### 5.1 Backend application

- `import app.models` → **OK** (all models load)
- `from app.main import app` → **OK**, **13 routes** registered:

```
GET  /api/v1/health
POST /api/v1/auth/register
POST /api/v1/auth/login
GET  /api/v1/me
GET  /api/v1/me/preferences
PUT  /api/v1/me/preferences
POST /api/v1/scans
GET  /api/v1/scans
GET  /api/v1/scans/{scan_id}
(+ /openapi.json, /docs, /docs/oauth2-redirect, /redoc)
```

### 5.2 Live services

- `nutrilens_backend` — **Up**, `0.0.0.0:8001 -> 8000`
- `nutrilens_db` — **Up (healthy)**, `postgres:17-alpine`, `0.0.0.0:5433 -> 5432`
- `GET http://localhost:8001/api/v1/health` → `{"data":{"status":"ok","version":"0.1.0","database":"ok"}, ...}`
- Database contains **26 application tables** + `alembic_version` (matches the Database Specification entity map exactly).

### 5.3 Authentication flow (tested end-to-end with curl)

| Request | Result |
|---------|--------|
| `POST /auth/register` (new user) | ✅ 200, returns `access_token` |
| `POST /auth/login` (correct password) | ✅ 200, returns `access_token` |
| `GET /me` (valid token) | ✅ 200, returns `{id, email, is_active}` |
| `GET /me/preferences` (valid token) | ✅ 200, returns defaults |
| `GET /me` (no token) | ✅ 401 `AUTH_REQUIRED` |
| `POST /auth/login` (wrong password) | ✅ 401 `AUTH_INVALID` |

Responses use the standard envelope `{data, request_id, timestamp}` from the API Specification. **One inconsistency found** — see §8.

### 5.4 Flutter application

- `flutter analyze` → **No issues found**
- `flutter test` → **5/5 passed** (after fixing the bug in §7.1)

---

## 6. Architecture vs specification — gap summary

| Spec requirement | Current state |
|------------------|---------------|
| 26 database tables per DB spec | ✅ Present in live DB |
| FastAPI backend + health endpoint | ✅ Running |
| Auth (register/login), user, preferences | ✅ Implemented and tested |
| Scan create/list/get | ✅ Routes exist (not yet exercised end-to-end) |
| Barcode / product endpoints | ❌ Not built (Phase 7) |
| Camera / OCR | ❌ Not built (Phase 8) |
| Ingredient intelligence | ❌ Only DB tables exist (Phase 9) |
| Nutrition engine | ❌ (Phase 10) |
| Personalization | ❌ (Phase 11) |
| Analysis & scoring | ❌ (Phase 12) |
| Recommendations / comparison | ❌ (Phase 13/15) |
| Grounded LLM explanation | ❌ Prompt template only (Phase 14) |
| Scan history UI | ❌ Placeholder screen (Phase 16) |
| Backend automated tests | ❌ **None exist** |

All "not built" items are expected — they belong to later phases.

---

## 7. Problems found and FIXED during this audit

### 7.1 Flutter widget test failing (real regression)

- **Symptom:** `flutter test` → 3 passed, **1 failed**. The report claimed 4/4 passing, which was stale.
- **Root cause:** A new authentication guard was added to `router.dart` (uncommitted). With only `onboarding_done` and `profile_setup_done` set, the router now redirects to `/login`, so the test that expected the Home screen's "Scan a Product" text found nothing.
- **Fix:** Updated `mobile/test/widget_test.dart` so the navigation test sets an `auth_token` (reflecting the new guarded flow), and **added a new test** that asserts an unauthenticated user is redirected to login.
- **Result:** `flutter test` → **5/5 passed**.

### 7.2 Android launcher icons deleted (would break the build)

- **Symptom:** All five `mipmap-*/ic_launcher.png` files were deleted (staged deletions) and nothing replaced them, while `AndroidManifest.xml` still references `@mipmap/ic_launcher`.
- **Impact:** Android resource linking would fail — the app could not be built or installed.
- **Fix:** Restored the five default launcher icons from the last commit (`git restore`). A properly branded icon remains a task for the UI phase (Phase 17).

---

## 8. Problems found, NOT yet fixed (recorded for later phases)

1. **No backend tests.** `backend/tests/` contains only `__init__.py` and `.gitkeep`. `pytest` collects **0 tests** (exit code 5). The Testing phase (Phase 20) must address this, but basic tests for existing auth/preferences endpoints would be valuable much sooner.
2. **Error-envelope inconsistency.** The API Specification says errors use `{"error": {"code", "message"...}}`. The login failure correctly returns that shape, but the authentication dependency returns `{"detail": {"code": "AUTH_REQUIRED", ...}}`. The Flutter `ApiClient` reads `data['error']`, so it would not parse the `AUTH_REQUIRED` case cleanly. Align these in Phase 6/19.
3. **Uncommitted work is at risk.** See §4.2. It should be committed (and reviewed) as a milestone.
4. **Duplicate specification PDFs** at the repository root (see §2).
5. **`docs/api/` and `database/migrations/` are empty placeholders** — fine for now, but note them so they are not forgotten.
6. **`pytest-asyncio` deprecation warning** (`asyncio_default_fixture_loop_scope` unset) — harmless now, but set the option when tests are added.
7. **`SECRET_KEY`** in `.env` is still the placeholder — must be changed before any real use (tracked for the Security phase).

---

## 9. Technology stack (confirmed)

- **Mobile:** Flutter 3.41.7 / Dart 3.11.5, Riverpod (state), GoRouter (navigation), Dio (HTTP), SharedPreferences (local storage).
- **Backend:** Python 3.12, FastAPI 0.115.5, SQLAlchemy 2, Alembic, Uvicorn, bcrypt + python-jose (JWT).
- **Database:** PostgreSQL 17 (Docker).
- **Infrastructure:** Docker + Docker Compose.
- **AI (planned):** Tesseract/pytesseract (OCR), Ollama `llama3.2:3b` (LLM explanation).

Ports on this machine are **8001** (backend) and **5433** (database) — non-standard, chosen to avoid clashes with another project already using 8000/5432 (see Decision 9).

---

## 10. Documentation conflicts found (important)

There are **three different phase-numbering schemes** across the documents, which is confusing and must be reconciled:

1. `RoadMap.docx` and the Blueprint describe a **12-phase** academic roadmap (Research, MVP, Database, OCR, …).
2. `PHASE_1_REPORT.md` labels Phase 1 as **"Repository Foundation"**, and `PHASE_2_REPORT.md` labels Phase 2 as **"Flutter Android Foundation"**.
3. The task's authoritative **22-phase** roadmap labels Phase 1 as **"Workspace Audit"** and Phase 2 as **"Repository & Architecture"**.

**Resolution adopted:** the **22-phase roadmap is authoritative.** Mapping the earlier work onto it:

- Old "Phase 1 — Repository Foundation" ≈ part of **Phase 2 (Repository & Architecture)**.
- Old "Phase 2 — Flutter Android Foundation" ≈ **Phase 3 (Flutter Android Foundation)**.

`WORKSPACE_AUDIT.md` (the old Phase-0 file) claimed "no code exists" — it is now stale and has been replaced by this document.

---

## 11. Commands used during the audit (recorded)

```bash
# Toolchain
flutter --version ; docker --version ; git --version

# Repository state
git log --oneline -30 ; git status --short

# Backend import + routes
backend/.venv/Scripts/python.exe -c "import sys; sys.path.insert(0,'backend'); import app.models; from app.main import app; print(len(app.routes))"

# Live services
docker ps
curl http://localhost:8001/api/v1/health
docker exec nutrilens_db psql -U nutrilens_user -d nutrilens -c "select tablename from pg_tables where schemaname='public' order by 1"

# Auth flow
curl -X POST http://localhost:8001/api/v1/auth/register -H "Content-Type: application/json" -d '{...}'
curl -X POST http://localhost:8001/api/v1/auth/login    -H "Content-Type: application/json" -d '{...}'
curl http://localhost:8001/api/v1/me            -H "Authorization: Bearer <token>"
curl http://localhost:8001/api/v1/me/preferences -H "Authorization: Bearer <token>"

# Flutter
cd mobile && flutter analyze
cd mobile && flutter test

# Backend tests
cd backend && .venv/Scripts/python.exe -m pytest -q      # → no tests ran (exit 5)

# Specification extraction (PDFs the editor could not parse)
pdftotext -layout docs/specs/<file>.pdf docs/specs/_extracted/<file>.txt
```

---

## 12. Risks

| Risk | Severity | Note |
|------|----------|------|
| Large uncommitted change set could be lost | **High** | Commit and review it (Phase 2). |
| No backend tests | **High** | Regressions like §7.1 can go unnoticed. |
| Android build not yet reproduced by this audit | Medium | Previous report cited a OneDrive file-lock; must confirm the app builds on an emulator in Phase 3. |
| Specification PDFs unreadable by tooling | Low | Mitigated by `docs/specs/_extracted/`. |
| Error-envelope mismatch (§8.2) | Low | Fix in Phase 6/19. |
| `SECRET_KEY` placeholder | Medium | Must change before real use. |

---

## 13. Recommended next phase

**Phase 2 — Repository & Architecture**

1. Review and **commit** the existing uncommitted backend/frontend work as a clean milestone.
2. Remove the duplicate specification PDFs from the repository root.
3. Confirm the architecture and repository layout match the System Architecture specification.
4. Add a **minimal backend test suite** (health + auth + preferences) so the project has a safety net early.
5. Document any remaining gaps between the specification and the implementation.

---

*Phase 1 (Workspace Audit) complete. Existing code verified; two real bugs found and fixed; all findings documented. Awaiting confirmation before starting Phase 2.*
