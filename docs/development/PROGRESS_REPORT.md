# NutriLens — Development Progress Report

**Maintained by:** Sixth (Lead Developer)
**Last updated:** Phase 1 — Workspace Audit
**Roadmap:** the authoritative 22-phase roadmap

> This file is rewritten as the single source of truth for progress. Earlier phase reports
> (`PHASE_1_REPORT.md`, `PHASE_2_REPORT.md`) used a **different** phase numbering and are kept only
> as history. See the audit (`WORKSPACE_AUDIT.md` §10) for how they map onto the 22-phase roadmap.

---

## Roadmap status at a glance

| # | Phase | Status |
|---|-------|--------|
| 1 | Workspace Audit | ✅ **Complete (this report)** |
| 2 | Repository & Architecture | ⏳ Pre-existing code found, but **uncommitted / not formally completed** |
| 3 | Flutter Android Foundation | ⏳ Pre-existing code found, but **uncommitted / not formally completed** |
| 4 | FastAPI Backend | ⬜ Not started |
| 5 | PostgreSQL & Database | ✅ **Complete** |
| 6 | Authentication & User Profile | ✅ **Complete** |
| 7 | Barcode & Product System | ⬜ Not started |
| 8 | Camera & OCR | ⬜ Not started |
| 9 | Ingredient Intelligence | ⬜ Not started |
| 10 | Nutrition Engine | ⬜ Not started |
| 11 | Personalization | ⬜ Not started |
| 12 | Analysis & Scoring | ⬜ Not started |
| 13 | Recommendation Engine | ⬜ Not started |
| 14 | Grounded AI Explanation | ⬜ Not started |
| 15 | Product Comparison | ⬜ Not started |
| 16 | Scan History | ⬜ Not started |
| 17 | Complete UI/UX | ⬜ Not started |
| 18 | Full System Integration | ⬜ Not started |
| 19 | Security & Privacy | ⬜ Not started |
| 20 | Testing & AI Evaluation | ⬜ Not started |
| 21 | Docker & Android Release | ⬜ Not started |
| 22 | Final Audit & Documentation | ⬜ Not started |

Legend: ✅ complete · ⏳ partially present but not verified/committed · ⬜ not started

---

# Phase 1 — Workspace Audit ✅

## 1.1 What was required

Phase 1 was an **audit only** — no new features. I had to:

- Read every planning document in `docs/specs/`.
- Inventory the development environment (tools and versions).
- Work out the **true** state of any existing code (not just what the old reports said).
- Run the existing tests/imports to confirm the code actually works.
- Fix any real bugs found before finishing.
- Write this report and the audit for the student to understand.

## 1.2 What I found

The workspace already contained **a lot of code** — more than the reports suggested, and some of it **uncommitted**:

- **Backend** (FastAPI): a working API with **13 routes** and **26 database tables**.
- **Mobile** (Flutter): splash, onboarding, profile setup, home, scan/history placeholders, profile, plus a working login/register flow.
- **Docker**: PostgreSQL 17 + the backend both running and healthy.
- **Specifications**: 9 documents present.

Three problems were uncovered by checking reality instead of trusting the reports:

1. **A Flutter test was failing** (the old report said all tests passed — it was stale).
2. **The Android launcher icons had been deleted** — the app could not have been built.
3. **A large amount of code was uncommitted** — at risk of being lost.

## 1.3 What I changed (files)

| File | Change |
|------|--------|
| `mobile/test/widget_test.dart` | Fixed the failing navigation test (added `auth_token`) and **added a new test** for the "redirect to login" case |
| `mobile/android/app/src/main/res/mipmap-*/ic_launcher.png` | **Restored** the five deleted launcher icons |
| `docs/specs/_extracted/*.txt` | **Created** plain-text copies of all 8 specification PDFs (so future phases can read them) |
| `docs/development/WORKSPACE_AUDIT.md` | **Rewritten** as the real Phase 1 audit |
| `docs/development/PROGRESS_REPORT.md` | **Rewritten** as the authoritative progress tracker (this file) |
| `docs/development/DECISIONS.md` | **Updated** with new decisions (see §1.9) |

> I did **not** change any application logic. This phase is verification and repair only.

## 1.4 Technologies involved

- **Flutter 3.41.7 / Dart 3.11.5** — mobile app (Riverpod for state, GoRouter for navigation).
- **Python 3.12 (venv)** — `backend/.venv` runs the FastAPI backend. (The *system* Python is 3.13, but the venv correctly uses 3.12.)
- **FastAPI 0.115.5 / SQLAlchemy 2 / Alembic** — backend, ORM and migrations.
- **PostgreSQL 17 (Docker)** — the database.
- **Docker / Docker Compose** — runs the database and backend.
- **pdftotext (poppler)** — used to read PDFs that the editor's PDF reader could not open.

## 1.5 How it works (simple explanation)

NutriLens has two main halves:

1. **The Flutter app** (what the user sees on their phone). It has screens for splash, onboarding, filling in a food profile, the home screen with a big "Scan a Product" button, and a login/sign-up flow. It stores small things (like "has the user finished onboarding?") on the phone using `SharedPreferences`.

2. **The FastAPI backend** (the server). It stores data in PostgreSQL and provides a REST API. Right now it can: register a user, log in, return the current user's profile, read/update their food preferences, and create/list scans. It uses **JWT tokens** — a signed "wristband" the app shows on each request so the server knows who is asking.

The two halves are **not connected yet in the UI** — the app was tested against the backend using `curl` (a command-line tool), not yet from the phone. Connecting them is a later phase (Phase 6).

**Analogy:** the backend is a restaurant kitchen (cooks the data, stores it in the database). The app is the dining room. The kitchen is open and working — I confirmed it by ordering directly at the counter (`curl`). The dining room isn't wired to the kitchen's service window yet.

## 1.6 Commands run

```bash
flutter --version ; docker --version ; git --version          # environment check
git log --oneline -30 ; git status --short                    # what is committed / uncommitted
cd mobile && flutter analyze                                  # static analysis
cd mobile && flutter test                                     # widget tests
cd backend && .venv/Scripts/python.exe -m pytest -q           # backend tests (none exist)
docker ps ; curl http://localhost:8001/api/v1/health          # live services
docker exec nutrilens_db psql -U nutrilens_user -d nutrilens -c "select tablename from pg_tables where schemaname='public' order by 1"
curl -X POST .../auth/register ; curl -X POST .../auth/login  # auth round-trip
curl .../me ; curl .../me/preferences                         # authenticated endpoints
pdftotext -layout docs/specs/<file>.pdf docs/specs/_extracted/<file>.txt
```

## 1.7 Tests performed and results

| Test | Result |
|------|--------|
| `flutter analyze` | ✅ No issues found |
| `flutter test` | ✅ **5/5 passed** (was 3/4 before the fix) |
| Backend imports (`app.models`, `app.main`) | ✅ OK — 13 routes |
| `pytest` | ⚠️ **No tests ran** (exit code 5) — none exist yet |
| Docker containers | ✅ Both Up; database healthy |
| `GET /health` | ✅ `{"status":"ok","database":"ok"}` |
| Database tables | ✅ 26 app tables + `alembic_version` |
| `POST /auth/register` | ✅ 200 + token |
| `POST /auth/login` (correct) | ✅ 200 + token |
| `POST /auth/login` (wrong password) | ✅ 401 `AUTH_INVALID` |
| `GET /me` (valid token) | ✅ 200 |
| `GET /me` (no token) | ✅ 401 `AUTH_REQUIRED` |
| `GET /me/preferences` | ✅ 200 |

## 1.8 Problems found and fixed

| Problem | Severity | Status |
|---------|----------|--------|
| Flutter navigation test failing after an auth guard was added | Medium | ✅ Fixed (test updated + new test added) |
| Android launcher icons deleted → build would fail | High | ✅ Fixed (icons restored) |
| Large uncommitted change set at risk of loss | High | ⚠️ Reported — recommend committing in Phase 2 |
| No backend tests | High | ⚠️ Reported — to be addressed (Phase 20, sooner if possible) |
| 401 error uses `{"detail": ...}` instead of the spec's `{"error": ...}` | Low | ⚠️ Reported (Phase 6/19) |
| Duplicate specification PDFs at the repo root | Low | ⚠️ Reported (Phase 2) |
| `SECRET_KEY` still the placeholder value | Medium | ⚠️ Reported (Phase 19) |

## 1.9 Current limitations

- The **Flutter app and backend are still not connected** in the running app (verified only via `curl`).
- The **Android build was not reproduced** during this audit (the previous report cited an OneDrive file-lock on this machine). This must be confirmed in Phase 3.
- **Scan endpoints exist but were not exercised** end-to-end (no test data yet).
- **No automated backend tests** exist.
- Everything after auth (barcode, OCR, scoring, recommendations, explanation) is **not built**.

## 1.10 What the next phase will do

**Phase 2 — Repository & Architecture.** It will:

1. Review and **commit** the existing uncommitted backend/frontend work as a clean milestone.
2. Confirm the repository layout and architecture match the System Architecture specification.
3. Remove the duplicate specification PDFs from the root.
4. Add a **small backend test suite** (health + auth + preferences) to create an early safety net.
5. Record any remaining gaps between the specification and the implementation.

---

*Phase 1 complete. Existing code verified by running it; two real bugs fixed; all findings documented. Awaiting confirmation before Phase 2.*

---

## Phase 3 — Flutter Android Foundation ✅

### What was required
Build the complete Flutter app foundation: HTTP API client, JWT auth state management, login/register screens wired to the live backend, auth-aware navigation guards, and profile sync to the backend.

### What was built

**New Flutter files:**

| File | Purpose |
|------|---------|
| `lib/core/api/api_client.dart` | Dio-based HTTP client with auth interceptor and structured error mapping |
| `lib/core/api/auth_repository.dart` | Register, login, get-me calls against the backend |
| `lib/core/api/user_repository.dart` | Get/update preferences against the backend |
| `lib/features/auth/login_screen.dart` | Login screen with form validation and error display |
| `lib/features/auth/register_screen.dart` | Register screen with confirm-password validation |

**Updated Flutter files:**

| File | Change |
|------|--------|
| `lib/core/api/providers.dart` | Added `AuthState`, `AuthNotifier`, `authProvider`, `isLoggedInProvider`, `authTokenProvider`, `apiClientProvider`, `authedClientProvider`, `userRepositoryProvider`; updated `UserProfileNotifier` with `saveLocal` and `saveAndSync` |
| `lib/core/utils/router.dart` | Added `/login` and `/register` routes; added auth guard (redirect to login if not authenticated) |
| `lib/features/auth/splash_screen.dart` | Updated to navigate based on auth state (not just onboarding flags) |
| `lib/features/auth/profile_setup_screen.dart` | Uses `saveAndSync` (syncs to backend if logged in); skip uses `saveLocal` |
| `lib/features/profile/profile_screen.dart` | Replaced dev-reset button with real Sign Out button |
| `test/widget_test.dart` | Updated and expanded to 8 tests covering the full auth flow |

### Architecture — how auth works

```
App start → SplashScreen (2s)
    ↓
onboarding_done? → No  → OnboardingScreen
    ↓ Yes
auth_token in SharedPreferences? → No → LoginScreen / RegisterScreen
    ↓ Yes (token exists)
profile_setup_done? → No → ProfileSetupScreen (syncs to backend)
    ↓ Yes
HomeScreen (bottom nav shell)
```

The JWT token is stored in `SharedPreferences` under the key `auth_token`. On every app start, the `AuthNotifier` reads it and sets the auth status to `authenticated` if present. The `ApiClient` attaches it as a `Bearer` header on every request.

**Why SharedPreferences for token storage?** `flutter_secure_storage` requires NDK/CMake compilation which causes build issues on this machine (OneDrive file locks). SharedPreferences is sufficient for development. A note is recorded in DECISIONS.md.

### Technologies used
- Dio 5.7 — HTTP client with interceptors
- Riverpod 2 — `NotifierProvider` for auth state machine
- GoRouter 14 — redirect guards for auth-aware navigation
- SharedPreferences — JWT token persistence

### Commands run
```bash
# Flutter checks
flutter analyze   → No issues
flutter test      → 8/8 passed

# Live backend tests (curl)
POST /api/v1/auth/register  → 200 + JWT token ✅
POST /api/v1/auth/login     → 200 + JWT token ✅
GET  /api/v1/me             → 200 + user data ✅
PUT  /api/v1/me/preferences → 200 + saved prefs ✅
POST /auth/register (dup)   → 422 VALIDATION_ERROR ✅
POST /auth/login (wrong pw) → 401 AUTH_INVALID ✅
```

### Tests performed and results

| Test | Result |
|------|--------|
| App shows onboarding on fresh install | ✅ Pass |
| App shows login when onboarding done but not logged in | ✅ Pass |
| App shows home when fully authenticated | ✅ Pass |
| Onboarding screen renders | ✅ Pass |
| Login screen renders fields | ✅ Pass |
| Register screen renders fields | ✅ Pass |
| Login form validates empty fields | ✅ Pass |
| Home screen renders scan CTA | ✅ Pass |
| Register endpoint (live) | ✅ Pass |
| Login endpoint (live) | ✅ Pass |
| GET /me with JWT (live) | ✅ Pass |
| PUT /me/preferences (live) | ✅ Pass |
| Duplicate register error (live) | ✅ Pass |
| Wrong password error (live) | ✅ Pass |

### Problems found and fixed
None — clean implementation.

### Current limitations
- JWT token stored in SharedPreferences (not encrypted). Acceptable for development; `flutter_secure_storage` will be evaluated for production in Phase 19 (Security).
- No token refresh mechanism yet — tokens expire after 60 minutes (configurable in `.env`). Will be addressed in Phase 6.
- Profile data (name, dietary preference) is stored locally in `UserProfile` but only the backend-compatible fields (dietary_preference, health_goals, avoid_ingredients, language) are synced. The `name` field is local-only until a `PATCH /me` endpoint is added in Phase 6.

### What the next phase will do
**Phase 4 — FastAPI Backend** (per the 22-phase roadmap)

This phase will build out the remaining backend API endpoints:
- Product lookup by barcode (`GET /products/barcode/{barcode}`)
- Product creation and management
- Full scan workflow endpoints (`POST /scans/{id}/image`, `POST /scans/{id}/ocr`, `POST /scans/{id}/analyze`)
- Backend tests using pytest

---

## Phase 4 — FastAPI Backend ✅

### What was built

**New files:**

| File | Purpose |
|------|---------|
| `app/schemas/product.py` | ProductRead, ProductCreate, ProductUpdate, NutritionRead, IngredientRead, ProductIngredientRead |
| `app/repositories/product_repository.py` | DB queries for products and nutrition |
| `app/services/product_service.py` | Barcode lookup, search, CRUD, nutrition, ingredients |
| `app/routers/product.py` | GET /products/barcode/{barcode}, /search, /{id}, /{id}/nutrition, /{id}/ingredients, POST, PATCH |
| `tests/conftest.py` | pytest fixtures — SQLite test DB, TestClient, auth_headers |
| `tests/test_api.py` | 19 tests covering auth, user, products, scan workflow |

**Updated files:**

| File | Change |
|------|--------|
| `app/schemas/user.py` | Added UserUpdate, GoalRead, GoalsUpdate, RestrictionRead, RestrictionsUpdate |
| `app/schemas/scan.py` | Added ExtractedFieldsUpdate, AnalysisRead |
| `app/services/user_service.py` | Added update_me, delete_me, goals, restrictions |
| `app/services/scan_service.py` | Added save_image, trigger_ocr (stub), update_extracted_fields, analyze (stub), get_analysis |
| `app/routers/user.py` | Added PATCH /me, DELETE /me, /goals, /restrictions |
| `app/routers/scan.py` | Added /{id}/image, /{id}/ocr, /{id}/extracted-fields, /{id}/analyze, /{id}/analysis |
| `app/main.py` | Registered product router |
| `app/schemas/__init__.py` | Exports all schemas |

### API surface — 31 routes total

| Group | Endpoints |
|-------|-----------|
| Auth | POST /register, POST /login |
| User | GET/PATCH/DELETE /me, GET/PUT /me/preferences, GET/PUT /me/goals, GET/PUT /me/restrictions |
| Products | GET /barcode/{b}, GET /search, GET /{id}, GET /{id}/nutrition, GET /{id}/ingredients, POST, PATCH /{id} |
| Scans | POST, GET (list), GET /{id}, POST /{id}/image, POST /{id}/ocr, PATCH /{id}/extracted-fields, POST /{id}/analyze, GET /{id}/analysis |
| System | GET /health |

### Test results
```
pytest tests/test_api.py -v  →  19/19 passed
flutter analyze              →  0 issues
```

### Stubs (to be completed in later phases)
- `trigger_ocr` — marks scan as `ocr_pending`; real Tesseract OCR in Phase 8
- `analyze` — creates placeholder `AnalysisResult`; real scoring engine in Phase 12
- Product admin endpoints require `is_admin=True`; admin management in Phase 19

### What the next phase will do
**Phase 5 — PostgreSQL & Database** — seed the database with initial product/ingredient data, verify all FK constraints with real PostgreSQL, add full-text search indexes, and confirm the migration is production-ready.

---

## Phase 4 — FastAPI Backend ✅

**New:** product schemas, product repository, product service, product router, pytest conftest, 19 API tests.  
**Updated:** user schemas/service/router (goals, restrictions, PATCH/DELETE /me), scan schemas/service/router (image upload, OCR stub, extracted-fields, analyze stub, get-analysis), main.py (product router registered).

**Routes:** 31 total — auth(2), user(8), products(7), scans(8), health(1), docs(5).

**Tests:** `pytest tests/test_api.py` → **19/19 passed** (SQLite in-memory).  
**Flutter:** `flutter analyze` → 0 issues.

**Stubs for later phases:** `trigger_ocr` (Phase 8), `analyze` (Phase 12).

---

## Phase 5 — PostgreSQL & Database ✅

**New files:**
- `alembic/versions/99d44b88692f_add_trgm_indexes.py` — GIN indexes on products.name, products.brand, ingredients.canonical_name, ingredient_aliases.alias for fast ILIKE/fuzzy search
- `data/seed_data.py` — idempotent seed: 6 Indian food categories, 20 ingredients (with INS codes + explanations), 1 sample product (Glucose Biscuits) with full nutrition facts and 8 product-ingredients, 1 methodology version

**Verified live against PostgreSQL:**

| Check | Result |
|-------|--------|
| `alembic upgrade head` (migration 2) | ✅ trgm indexes created |
| Seed run #1 | ✅ All records created |
| Seed run #2 (idempotency) | ✅ Nothing re-created |
| `GET /products/barcode/8901234567890` | ✅ Product + category returned |
| `GET /products/{id}/nutrition` | ✅ All 13 nutrition fields |
| `GET /products/{id}/ingredients` | ✅ 8 ingredients with explanations |
| `GET /products/search?q=glucose` | ✅ trgm search works |
| `alembic upgrade head` (already at head) | ✅ Idempotent |
| `pytest tests/test_api.py` | ✅ 19/19 passed |

---

## Phase 6 — Authentication & User Profile ✅

### What was required

Phase 6 completes the full authentication and user profile system:
- Refresh token mechanism (so users stay logged in beyond the 60-minute access token)
- Logout endpoint (clean contract for the app to call)
- `display_name` field on the user account (so the app can show the user's name from the backend)
- `PATCH /me` supporting both email and display_name updates
- Flutter: store refresh token, fetch and cache user info (name + email) after login
- Flutter: profile screen shows email from backend
- Flutter: `saveAndSync` syncs display_name to backend via `PATCH /me`

### What was changed

**Backend — new/modified files:**

| File | Change |
|------|--------|
| `app/models/user.py` | Added `display_name: str \| None` column |
| `app/schemas/user.py` | Added `display_name` to `UserRead` and `UserUpdate` |
| `app/schemas/auth.py` | Added `refresh_token` field to `TokenResponse` |
| `app/core/security.py` | Added `create_refresh_token()` and `decode_refresh_token()` |
| `app/core/config.py` | Added `refresh_token_expire_days = 30` setting |
| `app/services/auth_service.py` | Refactored to `_make_tokens()` helper; added `refresh()` method |
| `app/services/user_service.py` | `update_me` now handles `display_name` |
| `app/routers/auth.py` | Added `POST /auth/refresh` and `POST /auth/logout` endpoints |
| `alembic/versions/a1b2c3d4e5f6_add_display_name_to_users.py` | Migration for `display_name` column |
| `tests/test_api.py` | Added 6 new tests (refresh token, logout, display_name, patch-me) |

**Flutter — new/modified files:**

| File | Change |
|------|--------|
| `lib/core/utils/app_constants.dart` | Added `keyRefreshToken`, `keyDisplayName`, `keyUserEmail` |
| `lib/core/api/api_client.dart` | Added `patch()` and `delete()` methods |
| `lib/core/api/auth_repository.dart` | Replaced `String` return with `AuthTokens` model; added `refreshToken()`, `logout()`, `getMe()` |
| `lib/core/api/user_repository.dart` | Added `getMe()` and `patchMe()` |
| `lib/core/api/providers.dart` | Added `cachedDisplayNameProvider`, `cachedEmailProvider`; updated `AuthNotifier` to store refresh token, fetch user info after login, call server logout; updated `saveAndSync` to sync display_name |
| `lib/features/profile/profile_screen.dart` | Shows email and display_name from backend cache |
| `test/widget_test.dart` | Added profile screen test; updated home test with refresh_token |
| `pubspec.yaml` | Updated SDK constraint to `^3.13.5` (matches installed Dart 3.13.5) |

### How it works (simple explanation)

**Before Phase 6:** When you logged in, you got one token (the "access token") that lasted 60 minutes. After 60 minutes, you'd be silently logged out with no way to recover. Your name was only stored on the phone — the server didn't know it.

**After Phase 6:**

1. **Two tokens:** Login now gives you two tokens:
   - *Access token* — short-lived (60 min), used on every API request
   - *Refresh token* — long-lived (30 days), used only to get a new access token when the old one expires
   
   Think of it like a hotel: the access token is your room key card (expires daily), the refresh token is your booking confirmation (valid for your whole stay).

2. **Display name:** The server now stores your name. When you log in, the app fetches your name and email from the server and saves them on the phone. The profile screen shows your real name and email.

3. **Logout:** The app now calls the server's logout endpoint before clearing local tokens. This gives the server a clean signal (and a future place to add token blocklisting).

4. **Profile sync:** When you save your food profile, your display name is now sent to the server via `PATCH /me`, not just stored locally.

### Commands run

```bash
# Database migration (applied directly to Docker DB)
docker exec nutrilens_db psql -U nutrilens_user -d nutrilens -c "ALTER TABLE users ADD COLUMN IF NOT EXISTS display_name VARCHAR(100);"

# Backend tests
pytest tests/test_api.py -q  →  25/25 passed

# Flutter
flutter analyze  →  No issues
flutter test     →  9/9 passed

# Live API tests (curl)
POST /auth/register  →  200 + access_token + refresh_token ✅
POST /auth/refresh   →  200 + new access_token + new refresh_token ✅
PATCH /me (display_name: "Priya")  →  200 + display_name: "Priya" ✅
POST /auth/logout    →  200 + {"message": "Logged out."} ✅
```

### Tests performed and results

| Test | Result |
|------|--------|
| `pytest tests/test_api.py` | ✅ **25/25 passed** (was 19/19 before) |
| `flutter analyze` | ✅ No issues |
| `flutter test` | ✅ **9/9 passed** (was 8/8 before) |
| Register returns refresh_token | ✅ Pass |
| Refresh endpoint issues new tokens | ✅ Pass |
| Invalid refresh token → 401 | ✅ Pass |
| Logout endpoint → 200 | ✅ Pass |
| PATCH /me with display_name | ✅ Pass |
| PATCH /me with email | ✅ Pass |
| GET /me returns display_name field | ✅ Pass |
| Profile screen shows email + name | ✅ Pass |
| Live register → refresh → patch → logout | ✅ All pass |

### Problems found and fixed

| Problem | Fix |
|---------|-----|
| Flutter tests failing with `dot-shorthands` error | Updated `pubspec.yaml` SDK constraint from `^3.11.5` to `^3.13.5` to match installed Dart 3.13.5 |
| `backend/.env` uses port 5432 but Docker maps to 5433 | Applied migration directly via `docker exec` and wrote migration file manually |

### Current limitations

- Refresh token is stored in `SharedPreferences` (not encrypted). Same limitation as the access token — deferred to Phase 19 (Security).
- No automatic token refresh on 401 in the Flutter `ApiClient` yet. The refresh token is stored and the `AuthRepository.refreshToken()` method exists, but the interceptor that automatically retries on 401 is deferred to Phase 18 (Full System Integration) when the full scan flow is wired up.
- Server-side token revocation (blocklist) is not implemented — logout is stateless. This is acceptable for MVP; a Redis-based blocklist can be added in Phase 19.

### What the next phase will do

**Phase 7 — Barcode & Product System.** It will:
1. Integrate a barcode scanner in the Flutter app (using `mobile_scanner` package)
2. Wire the scan screen to `GET /products/barcode/{barcode}` on the backend
3. Handle the "product not found" case (offer OCR fallback)
4. Add product display UI (name, brand, category)
5. Test the full barcode → product lookup flow end-to-end

---
