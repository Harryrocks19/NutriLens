# NutriLens — Technical Decisions Log
**Maintained by:** Sixth (Lead Developer)

This file records important technical decisions, why they were made, and what alternatives were considered.

---

## Decision 1 — Replace `passlib` with direct `bcrypt`
**Phase:** 1 (Audit)  
**Date:** Phase 1 audit  

**Decision:** Remove `passlib[bcrypt]` from the project. Use the `bcrypt` library directly for password hashing and verification.

**Why:** `passlib` 1.7.4 is unmaintained and incompatible with `bcrypt` 4.x. The `bcrypt` library removed the `__about__` module attribute that `passlib` relies on to detect the version. This caused a hard crash whenever `hash_password()` was called. Since `passlib` was only used as a thin wrapper around `bcrypt`, removing it and calling `bcrypt` directly is simpler and more reliable.

**Alternatives considered:**
- Pin `bcrypt` to 3.x — rejected because 3.x has known security issues and is no longer maintained
- Patch `passlib` — rejected because `passlib` is abandoned upstream
- Switch to `argon2-cffi` — valid option but adds a new dependency; bcrypt is already installed and sufficient

---

## Decision 2 — `allowed_origins` stored as comma-separated string
**Phase:** 1 (Audit)  
**Date:** Phase 1 audit  

**Decision:** Declare `allowed_origins` as `str` in `Settings` and expose `allowed_origins_list: list[str]` as a `@property`.

**Why:** `pydantic-settings` tries to JSON-decode any `list[str]` field it reads from a `.env` file. A comma-separated string like `http://localhost,http://10.0.2.2` is not valid JSON, so it crashes. Storing as a plain string and splitting in a property avoids this without requiring the `.env` format to change.

**Alternatives considered:**
- Store as JSON in `.env` (e.g. `["http://localhost"]`) — works but is ugly and error-prone for developers editing the file
- Use `pydantic-settings` `env_parse_none_str` — not applicable here

---

## Decision 3 — Flutter state management: Riverpod
**Phase:** 2 (Flutter Foundation)  

**Decision:** Use `flutter_riverpod` for all state management.

**Why:** Riverpod is compile-safe (no runtime ProviderNotFoundException), testable without BuildContext, and works well with GoRouter redirects. The project uses `NotifierProvider` for mutable state (UserProfile) and plain `Provider` for derived read-only state (onboarding flags).

**Alternatives considered:**
- `Provider` package — older, less type-safe
- `BLoC` — more boilerplate than needed for this project size
- `GetX` — opinionated, harder to test

---

## Decision 4 — Navigation: GoRouter with ShellRoute
**Phase:** 2 (Flutter Foundation)  

**Decision:** Use `go_router` with a `ShellRoute` for the bottom navigation shell and redirect guards for the onboarding flow.

**Why:** GoRouter's declarative redirect system cleanly handles the splash → onboarding → profile setup → home flow without imperative navigation logic scattered across screens. `ShellRoute` keeps the bottom navigation bar persistent across the four main tabs.

---

## Decision 5 — Local profile storage in Phase 2 (SharedPreferences)
**Phase:** 2 (Flutter Foundation)  

**Decision:** Store onboarding completion and user profile in `SharedPreferences` for Phase 2. Replace with backend-authenticated storage in Phase 6.

**Why:** The backend auth system is not built yet in Phase 2. Using SharedPreferences allows the Flutter UI to be built and tested independently. The profile data model (`UserProfile`) is already defined and will be serialised to/from the backend in Phase 6 without changing the UI layer.

---

## Decision 6 — `email-validator` added as explicit dependency
**Phase:** 1 (Audit)  

**Decision:** Add `email-validator==2.3.0` to `requirements.txt` explicitly.

**Why:** `pydantic[email]` is a pydantic extra that installs `email-validator`. Without it, any schema using `EmailStr` crashes at import time. It was missing from `requirements.txt`, meaning a fresh `pip install -r requirements.txt` would produce a broken environment.

---

## Decision 7 — Single `.env` at root, copied to `backend/.env`
**Phase:** 1 (Audit)  

**Decision:** Keep the authoritative `.env` at the project root (for Docker Compose). Copy it to `backend/.env` for local development runs.

**Why:** Docker Compose reads `env_file: .env` from the project root. The FastAPI `pydantic-settings` config reads `.env` from the working directory, which is `backend/` when running `uvicorn` locally. Both need the same values. The simplest solution is to keep one source of truth at the root and copy it when needed. A future improvement would be to configure `config.py` to search parent directories.

---

## Decision 8 — PostgreSQL 17 instead of 18
**Phase:** 2 (Repository & Architecture)

**Decision:** Use `postgres:17-alpine` in Docker Compose instead of `postgres:18-alpine`.

**Why:** PostgreSQL 18 is currently in beta and has no stable Docker image on Docker Hub. `postgres:18-alpine` does not exist as a pullable image. PostgreSQL 17 is the current stable release and is fully supported by all dependencies (SQLAlchemy, psycopg2, Alembic).

---

## Decision 9 — Non-standard ports (8001, 5433) for local development
**Phase:** 2 (Repository & Architecture)

**Decision:** Run NutriLens backend on port 8001 and PostgreSQL on port 5433 in Docker Compose.

**Why:** Another project (`sovereign_*`) is already running on this machine using ports 8000 and 5432. To avoid port conflicts, NutriLens uses 8001 and 5433 locally. The containers themselves still listen on their standard ports (8000 and 5432 internally) — only the host-side mapping changes. This does not affect production deployment where ports will be standard.

**Impact:** Flutter app `apiBaseUrl` updated to `http://10.0.2.2:8001`.

---

## Decision 10 — The 22-phase roadmap is authoritative
**Phase:** 1 (Workspace Audit)

**Decision:** Treat the **22-phase** roadmap (Workspace Audit, Repository & Architecture, Flutter Android Foundation, …) as the single authoritative plan. The older 12-phase roadmap in `RoadMap.docx`/Blueprint and the ad-hoc numbering in `PHASE_1_REPORT.md` / `PHASE_2_REPORT.md` are treated as historical context only.

**Why:** Three different phase-numbering schemes existed in the workspace, which made it impossible to say "which phase are we on?" reliably. The task instruction defines 22 phases, so that is the convention used everywhere going forward.

**Mapping applied:** old "Phase 1 — Repository Foundation" ≈ part of today's Phase 2; old "Phase 2 — Flutter Android Foundation" ≈ today's Phase 3.

---

## Decision 11 — Keep plain-text copies of the specification PDFs
**Phase:** 1 (Workspace Audit)

**Decision:** Generate `docs/specs/_extracted/*.txt` (via `pdftotext`) containing the text of every specification PDF, and commit them alongside the originals.

**Why:** The editor's built-in PDF reader rejects 5 of the 8 specifications with `bad XRef entry`. The PDFs themselves are **valid** (poppler reads them fine) — the limitation is in the reader. Without text copies, every future phase would struggle to read its own requirements. Text copies are greppable and openable by any tool.

**Alternatives considered:**
- Install a Python PDF library (e.g. `pypdf`) into the backend venv — rejected: adds a runtime project dependency for a documentation problem, and the task rules say not to add unnecessary dependencies.
- Convert at read time using `pdftotext` each phase — works, but easy to forget; committed text is more robust.

**Note:** the originals remain the source of truth; the `_extracted/` folder is a convenience mirror.

---

## Decision 12 — Restore the deleted Android launcher icons
**Phase:** 1 (Workspace Audit)

**Decision:** Restore the five default `mipmap-*/ic_launcher.png` files that had been deleted, rather than leaving them missing.

**Why:** `AndroidManifest.xml` still references `@mipmap/ic_launcher`. With the resource absent, Android resource linking fails and the app cannot be built or installed. Restoring the last-committed (default Flutter) icons immediately returns the project to a buildable state. A properly designed, branded icon is deferred to the UI/UX phase (Phase 17).

**Alternatives considered:**
- Generate a custom icon now — rejected: icon design belongs to the UI phase and needs the student's input.

---

## Decision 13 — Update the navigation widget test, keep the auth guard
**Phase:** 1 (Workspace Audit)

**Decision:** Keep the new authentication redirect in `router.dart` and fix `widget_test.dart` to match it (set an `auth_token`, and add a test that an unauthenticated user is redirected to login).

**Why:** The auth guard is correct and expected behaviour for the product (a user must sign in before reaching Home). The test was simply out of date after the guard was added. Fixing the test (and adding coverage for the new behaviour) is better than weakening the app to satisfy a stale test.

**Alternatives considered:**
- Remove the auth guard — rejected: it would leave protected screens reachable without sign-in.

---

## Decision 10 — SharedPreferences for JWT token storage (development)
**Phase:** 3 (Flutter Android Foundation)

**Decision:** Store the JWT access token in `SharedPreferences` during development rather than `flutter_secure_storage`.

**Why:** `flutter_secure_storage` requires NDK and CMake compilation. On this machine the project is on OneDrive which holds file locks during Gradle's CMake step, causing build failures. SharedPreferences is sufficient for development and testing. The token is not a password — it is a short-lived (60-minute) access token. Production hardening with `flutter_secure_storage` is scheduled for Phase 19 (Security & Privacy).

---

## Decision 11 — AuthNotifier as a state machine
**Phase:** 3 (Flutter Android Foundation)

**Decision:** Model auth state as an explicit state machine (`AuthStatus`: initial → loading → authenticated/unauthenticated/error) using Riverpod `NotifierProvider`.

**Why:** An explicit state machine makes loading spinners, error messages, and navigation triggers straightforward and testable. The UI watches `authProvider` and reacts to status changes without imperative callbacks.

---

## Decision 12 — Profile sync is non-fatal
**Phase:** 3 (Flutter Android Foundation)

**Decision:** When `saveAndSync` fails to reach the backend, the local profile save still succeeds silently.

**Why:** The user's profile is saved locally first. A network failure during sync should not block the user from continuing. The profile will be re-synced the next time the user edits it. This follows the spec's guidance on graceful offline handling.

---

## Decision 13 — Stateless JWT logout for MVP
**Phase:** 6 (Authentication & User Profile)

**Decision:** `POST /auth/logout` is a stateless endpoint — it returns 200 but does not blocklist the token server-side. The client is responsible for discarding both tokens.

**Why:** A server-side token blocklist requires a fast shared store (typically Redis). Redis is not in the current stack. For MVP, the access token is short-lived (60 min) and the refresh token is long-lived (30 days) but only used explicitly. The risk of a stolen token being replayed is low in the development context. A Redis blocklist is planned for Phase 19 (Security).

**Alternatives considered:**
- Redis blocklist now — rejected: adds infrastructure dependency before it's needed
- Database blocklist — rejected: too slow for every request validation

---

## Decision 14 — Refresh token stored in SharedPreferences
**Phase:** 6 (Authentication & User Profile)

**Decision:** Store the refresh token in `SharedPreferences` alongside the access token.

**Why:** Consistent with Decision 10 (access token in SharedPreferences). Both tokens have the same storage risk profile. The refresh token is longer-lived but is only sent to one endpoint (`/auth/refresh`), not on every request. Production hardening with `flutter_secure_storage` covers both tokens in Phase 19.

---

## Decision 15 — display_name is a separate field from email
**Phase:** 6 (Authentication & User Profile)

**Decision:** Add `display_name VARCHAR(100) NULLABLE` to the `users` table rather than deriving a display name from the email address.

**Why:** The spec requires a user-editable name for personalization ("Tell NutriLens about yourself"). Using the email prefix as a display name is fragile and exposes PII. A separate nullable field lets users set a name without requiring it, and keeps the email address as a login credential only.

---

## Decision 16 — Automatic token refresh deferred to Phase 18
**Phase:** 6 (Authentication & User Profile)

**Decision:** The refresh token infrastructure (storage, `refreshToken()` method, `AuthTokens` model) is built in Phase 6, but the automatic 401-retry interceptor in `ApiClient` is deferred to Phase 18 (Full System Integration).

**Why:** An automatic retry interceptor needs to be tested end-to-end with real API calls from the app. In Phase 6, the app is not yet making authenticated product/scan calls. Adding the interceptor now without being able to test it properly risks introducing subtle bugs. The infrastructure is ready; the wiring happens when the full flow exists.
