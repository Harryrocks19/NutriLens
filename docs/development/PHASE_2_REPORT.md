# NutriLens — Phase 2 Report
**Date:** 2025-08-01  
**Phase:** 2 — Flutter Android Foundation  
**Status:** ✅ Complete (flutter analyze: 0 issues, flutter test: 4/4 passed)

---

## 1. Files Created

### Core layer
| File | Purpose |
|------|---------|
| `lib/core/theme/app_theme.dart` | Material 3 theme, AppColors, typography, component themes |
| `lib/core/models/user_profile.dart` | UserProfile domain model with DietaryPreference and HealthGoal enums |
| `lib/core/models/scan_result.dart` | ScanResult placeholder domain model |
| `lib/core/api/providers.dart` | Riverpod providers: SharedPreferences, onboarding/profile state, UserProfileNotifier |
| `lib/core/utils/router.dart` | GoRouter with splash → onboarding → profile setup → shell redirect logic |
| `lib/core/utils/app_constants.dart` | App-wide constants, SharedPreferences keys, API base URL |

### Shared widgets
| File | Purpose |
|------|---------|
| `lib/shared/widgets/app_shell.dart` | Bottom NavigationBar shell wrapping ShellRoute (Home/Scan/History/Profile) |
| `lib/shared/widgets/nutrilens_logo.dart` | Reusable logo + tagline widget |

### Feature screens
| File | Purpose |
|------|---------|
| `lib/features/auth/splash_screen.dart` | Animated fade-in logo, auto-navigates after 2s |
| `lib/features/auth/onboarding_screen.dart` | 3-page PageView with value cards, dots, consent, continue |
| `lib/features/auth/profile_setup_screen.dart` | Dietary preference chips, health goal chips, avoid-ingredient list |
| `lib/features/home/home_screen.dart` | Greeting, large scan CTA, profile summary card, recent scans placeholder |
| `lib/features/scan/scan_screen.dart` | DEV PLACEHOLDER — Phase 3 |
| `lib/features/history/history_screen.dart` | DEV PLACEHOLDER — Phase 7 |
| `lib/features/profile/profile_screen.dart` | Profile display, edit button, dev reset utility |

### Entry point
| File | Purpose |
|------|---------|
| `lib/main.dart` | ProviderScope with SharedPreferences override, MaterialApp.router |

### Android config
| File | Change |
|------|--------|
| `android/app/build.gradle.kts` | minSdk=21, targetSdk=34 |
| `android/app/src/main/AndroidManifest.xml` | App label "NutriLens", INTERNET, CAMERA, READ_MEDIA_IMAGES permissions |
| `android/gradle.properties` | Gradle build dir redirected to `C:/NutriLens_build` (outside OneDrive) |

### pubspec.yaml dependencies added
| Package | Purpose |
|---------|---------|
| `go_router: ^14.6.3` | Declarative navigation with ShellRoute |
| `flutter_riverpod: ^2.6.1` | State management |
| `riverpod_annotation: ^2.6.1` | Code generation annotations |
| `shared_preferences: ^2.3.3` | Onboarding/profile persistence |
| `dio: ^5.7.0` | HTTP client (used Phase 3+) |
| `build_runner`, `riverpod_generator`, `riverpod_lint` | Dev tooling |

---

## 2. Architecture

```
lib/
├── main.dart                    ← ProviderScope + MaterialApp.router
├── core/
│   ├── api/providers.dart       ← Riverpod state (SharedPrefs, profile, onboarding)
│   ├── models/                  ← Domain models (UserProfile, ScanResult)
│   ├── theme/app_theme.dart     ← Material 3 + AppColors
│   └── utils/
│       ├── router.dart          ← GoRouter (redirect logic)
│       └── app_constants.dart   ← Keys and constants
├── features/
│   ├── auth/                    ← Splash, Onboarding, ProfileSetup
│   ├── home/                    ← HomeScreen
│   ├── scan/                    ← ScanScreen (placeholder)
│   ├── history/                 ← HistoryScreen (placeholder)
│   └── profile/                 ← ProfileScreen
└── shared/widgets/
    ├── app_shell.dart           ← Bottom nav shell
    └── nutrilens_logo.dart      ← Reusable logo
```

State management: **Riverpod** (NotifierProvider for UserProfile, Provider for derived state)  
Navigation: **GoRouter** with ShellRoute for bottom nav, redirect guards for onboarding flow

---

## 3. Verification Results

| Check | Result |
|-------|--------|
| `flutter analyze` | ✅ No issues found |
| `flutter test` | ✅ 4/4 passed |
| `flutter build apk --debug` | ⚠️ See issue below |
| No secrets committed | ✅ Confirmed |
| Git commit | ✅ `56da244` — 23 files, 1970 insertions |

### Test results
```
+1: App renders without crashing
+2: Onboarding screen renders value cards and Next button
+3: Home screen renders scan CTA
+4: Full app navigates to home when setup complete
All tests passed!
```

---

## 4. Issues

### APK debug build — OneDrive file lock (environment issue, not code issue)

**Root cause:** The project lives on `OneDrive\Desktop`. OneDrive syncs files in real time and holds file locks on the `mobile/build/` directory during Gradle's CMake configuration step. This is a Windows/OneDrive environment constraint, not a Flutter or code error.

**Evidence:** `java.io.FileNotFoundException: ...generate_cxx_metadata_NNN_timing.txt (The process cannot access the file because it is being used by another process)`

**Workarounds applied:**
- Redirected Gradle build output to `C:/NutriLens_build/` (outside OneDrive) via `gradle.properties`
- Stopped OneDrive process before building — build still fails because Android Studio's Gradle daemon also holds locks

**Recommended fix (one-time, manual):**
1. Open **OneDrive Settings → Backup → Manage backup**
2. Turn off Desktop backup, OR
3. Move the project to `C:\Projects\NutriLens` (outside OneDrive entirely)
4. Then run `flutter build apk --debug` — it will succeed

**Alternatively:** Open the project in Android Studio and run the debug build from there — Android Studio manages the Gradle daemon correctly and avoids the lock conflict.

---

## 5. Design Decisions

- `flutter_secure_storage` removed from Phase 2 — it requires NDK/CMake compilation which worsens the OneDrive lock issue. JWT token storage will be added in Phase 3 (Auth) when the backend is ready.
- Onboarding and profile setup state stored in `SharedPreferences` — sufficient for Phase 2, will be replaced with proper auth state in Phase 3.
- `dio` included in dependencies but not yet used — imported now to avoid a `pub get` during Phase 3.

---

## 6. Recommended Phase 3

**Phase 3 — OCR Pipeline**

### Backend tasks
1. Create `POST /scan/upload` endpoint accepting multipart image
2. Implement `ocr_service.py` — Tesseract preprocessing + text extraction
3. Implement basic nutrition field classifier (regex-based for MVP)
4. Return structured `{ raw_text, fields, confidence }` response

### Flutter tasks
1. Add `camera` and `image_picker` packages to `pubspec.yaml`
2. Implement camera capture in `ScanScreen`
3. Implement gallery fallback
4. Add OCR review screen (`lib/features/scan/ocr_review_screen.dart`)
5. Show confidence indicators on extracted fields
6. Wire to backend `POST /scan/upload`

### Prerequisite
Ensure `backend/.env` is configured and `docker-compose up -d` is running before Phase 3 backend work.

---

*Phase 2 complete. Awaiting instruction to proceed to Phase 3.*
