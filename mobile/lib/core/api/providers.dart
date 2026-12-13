import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../models/product.dart';
import '../models/user_profile.dart';
import '../utils/app_constants.dart';
import 'api_client.dart';
import 'auth_repository.dart';
import 'ocr_repository.dart';
import 'product_repository.dart';
import 'user_repository.dart';

// ── SharedPreferences ────────────────────────────────────────
final sharedPreferencesProvider = Provider<SharedPreferences>((ref) {
  throw UnimplementedError('Override in ProviderScope');
});

// ── Secure storage (tokens, sensitive data) ─────────────────
final secureStorageProvider = Provider<FlutterSecureStorage>((ref) {
  return const FlutterSecureStorage();
});

// ── Onboarding / profile setup flags ────────────────────────
final onboardingDoneProvider = Provider<bool>((ref) {
  final prefs = ref.watch(sharedPreferencesProvider);
  return prefs.getBool(AppConstants.keyOnboardingDone) ?? false;
});

final profileSetupDoneProvider = Provider<bool>((ref) {
  final prefs = ref.watch(sharedPreferencesProvider);
  return prefs.getBool(AppConstants.keyProfileSetupDone) ?? false;
});

// ── Auth token (from secure storage) ────────────────────────
final authTokenProvider = FutureProvider<String?>((ref) async {
  final storage = ref.watch(secureStorageProvider);
  return storage.read(key: AppConstants.keyAuthToken);
});

// Refresh token (from secure storage)
final refreshTokenProvider = FutureProvider<String?>((ref) async {
  final storage = ref.watch(secureStorageProvider);
  return storage.read(key: AppConstants.keyRefreshToken);
});

final isLoggedInProvider = Provider<bool>((ref) {
  final asyncToken = ref.watch(authTokenProvider);
  return asyncToken.maybeWhen(
    data: (token) => token != null,
    orElse: () => false,
  );
});

// ── Cached user info (display_name, email) ───────────────────
final cachedDisplayNameProvider = Provider<String?>((ref) {
  final prefs = ref.watch(sharedPreferencesProvider);
  return prefs.getString(AppConstants.keyDisplayName);
});

final cachedEmailProvider = Provider<String?>((ref) {
  final prefs = ref.watch(sharedPreferencesProvider);
  return prefs.getString(AppConstants.keyUserEmail);
});

// ── API client (unauthenticated) ─────────────────────────────
final apiClientProvider = Provider<ApiClient>((ref) => ApiClient(
      onTokenRefresh: () async {
        // Unauthenticated client cannot refresh
        return null;
      },
    ));

// ── Auth repository ──────────────────────────────────────────
final authRepositoryProvider = Provider<AuthRepository>((ref) {
  return AuthRepository(ref.watch(apiClientProvider));
});

// ── Authenticated API client (with auto-refresh on 401) ──────
final authedClientProvider = Provider<ApiClient?>((ref) {
  final asyncToken = ref.watch(authTokenProvider);
  final token = asyncToken.value;
  if (token == null) return null;
  return ApiClient(
    token: token,
    onTokenRefresh: () async {
      final storage = ref.read(secureStorageProvider);
      final refreshToken = await storage.read(key: AppConstants.keyRefreshToken);
      if (refreshToken == null) return null;
      try {
        final repo = ref.read(authRepositoryProvider);
        final tokens = await repo.refreshToken(refreshToken);
        // Persist new tokens
        await storage.write(key: AppConstants.keyAuthToken, value: tokens.accessToken);
        await storage.write(key: AppConstants.keyRefreshToken, value: tokens.refreshToken);
        return tokens.accessToken;
      } catch (_) {
        return null;
      }
    },
  );
});

// ── User repository (authenticated) ─────────────────────────
final userRepositoryProvider = Provider<UserRepository?>((ref) {
  final client = ref.watch(authedClientProvider);
  if (client == null) return null;
  return UserRepository(client);
});

// ── Product repository (authenticated) ───────────────────────
final productRepositoryProvider = Provider<ProductRepository?>((ref) {
  final client = ref.watch(authedClientProvider);
  if (client == null) return null;
  return ProductRepository(client);
});

// ── OCR repository (authenticated) ───────────────────────────
final ocrRepositoryProvider = Provider<OcrRepository?>((ref) {
  final client = ref.watch(authedClientProvider);
  if (client == null) return null;
  return OcrRepository(client);
});

// ── Barcode product lookup ────────────────────────────────────
enum BarcodeState { idle, loading, found, notFound, error }

class BarcodeResult {
  const BarcodeResult({
    this.state = BarcodeState.idle,
    this.product,
    this.scannedBarcode,
    this.errorMessage,
  });
  final BarcodeState state;
  final Product? product;
  final String? scannedBarcode;
  final String? errorMessage;

  BarcodeResult copyWith({
    BarcodeState? state,
    Product? product,
    String? scannedBarcode,
    String? errorMessage,
  }) =>
      BarcodeResult(
        state: state ?? this.state,
        product: product ?? this.product,
        scannedBarcode: scannedBarcode ?? this.scannedBarcode,
        errorMessage: errorMessage,
      );
}

class BarcodeNotifier extends Notifier<BarcodeResult> {
  @override
  BarcodeResult build() => const BarcodeResult();

  Future<void> lookup(String barcode) async {
    state = BarcodeResult(state: BarcodeState.loading, scannedBarcode: barcode);
    final repo = ref.read(productRepositoryProvider);
    if (repo == null) {
      state = BarcodeResult(
        state: BarcodeState.error,
        scannedBarcode: barcode,
        errorMessage: 'Not logged in.',
      );
      return;
    }
    try {
      final product = await repo.getByBarcode(barcode);
      state = BarcodeResult(
        state: BarcodeState.found,
        product: product,
        scannedBarcode: barcode,
      );
    } on ApiException catch (e) {
      if (e.code == 'PRODUCT_NOT_FOUND' || e.code == 'BARCODE_INVALID') {
        state = BarcodeResult(
          state: BarcodeState.notFound,
          scannedBarcode: barcode,
          errorMessage: e.message,
        );
      } else {
        state = BarcodeResult(
          state: BarcodeState.error,
          scannedBarcode: barcode,
          errorMessage: e.message,
        );
      }
    } catch (_) {
      state = BarcodeResult(
        state: BarcodeState.error,
        scannedBarcode: barcode,
        errorMessage: 'Could not connect to server.',
      );
    }
  }

  void reset() => state = const BarcodeResult();
}

final barcodeProvider = NotifierProvider<BarcodeNotifier, BarcodeResult>(BarcodeNotifier.new);

// ── Auth notifier ────────────────────────────────────────────
enum AuthStatus { initial, loading, authenticated, unauthenticated, error }

class AuthState {
  const AuthState({
    this.status = AuthStatus.initial,
    this.token,
    this.errorMessage,
  });
  final AuthStatus status;
  final String? token;
  final String? errorMessage;

  AuthState copyWith({AuthStatus? status, String? token, String? errorMessage}) {
    return AuthState(
      status: status ?? this.status,
      token: token ?? this.token,
      errorMessage: errorMessage,
    );
  }
}

class AuthNotifier extends Notifier<AuthState> {
  @override
  AuthState build() {
    // Secure storage reads are async; start unauthenticated and let the app
    // re-evaluate after init. Tokens are persisted in flutter_secure_storage.
    return const AuthState(status: AuthStatus.unauthenticated);
  }

  Future<void> login(String email, String password) async {
    state = state.copyWith(status: AuthStatus.loading, errorMessage: null);
    try {
      final repo = ref.read(authRepositoryProvider);
      final tokens = await repo.login(email, password);
      await _saveTokens(tokens);
      await _fetchAndCacheUserInfo(tokens.accessToken);
      state = AuthState(status: AuthStatus.authenticated, token: tokens.accessToken);
    } on ApiException catch (e) {
      state = state.copyWith(status: AuthStatus.error, errorMessage: e.message);
    } catch (_) {
      state = state.copyWith(
        status: AuthStatus.error,
        errorMessage: 'An unexpected error occurred.',
      );
    }
  }

  Future<void> register(String email, String password) async {
    state = state.copyWith(status: AuthStatus.loading, errorMessage: null);
    try {
      final repo = ref.read(authRepositoryProvider);
      final tokens = await repo.register(email, password);
      await _saveTokens(tokens);
      await _fetchAndCacheUserInfo(tokens.accessToken);
      state = AuthState(status: AuthStatus.authenticated, token: tokens.accessToken);
    } on ApiException catch (e) {
      state = state.copyWith(status: AuthStatus.error, errorMessage: e.message);
    } catch (_) {
      state = state.copyWith(
        status: AuthStatus.error,
        errorMessage: 'An unexpected error occurred.',
      );
    }
  }

  Future<void> logout() async {
    final storage = ref.read(secureStorageProvider);
    final token = await storage.read(key: AppConstants.keyAuthToken);
    // Best-effort server logout
    if (token != null) {
      try {
        await ref.read(authRepositoryProvider).logout(token);
      } catch (_) {}
    }
    await storage.delete(key: AppConstants.keyAuthToken);
    await storage.delete(key: AppConstants.keyRefreshToken);
    final prefs = ref.read(sharedPreferencesProvider);
    await prefs.remove(AppConstants.keyDisplayName);
    await prefs.remove(AppConstants.keyUserEmail);
    await prefs.setBool(AppConstants.keyProfileSetupDone, false);
    state = const AuthState(status: AuthStatus.unauthenticated);
  }

  Future<void> _saveTokens(AuthTokens tokens) async {
    final storage = ref.read(secureStorageProvider);
    await storage.write(key: AppConstants.keyAuthToken, value: tokens.accessToken);
    await storage.write(key: AppConstants.keyRefreshToken, value: tokens.refreshToken);
  }

  Future<void> _fetchAndCacheUserInfo(String accessToken) async {
    try {
      final repo = ref.read(authRepositoryProvider);
      final me = await repo.getMe(accessToken);
      final prefs = ref.read(sharedPreferencesProvider);
      if (me['display_name'] != null) {
        await prefs.setString(AppConstants.keyDisplayName, me['display_name'] as String);
      }
      if (me['email'] != null) {
        await prefs.setString(AppConstants.keyUserEmail, me['email'] as String);
      }
    } catch (_) {
      // Non-fatal — user info will be fetched next time
    }
  }
}

final authProvider = NotifierProvider<AuthNotifier, AuthState>(AuthNotifier.new);

// ── User profile notifier ────────────────────────────────────
class UserProfileNotifier extends Notifier<UserProfile> {
  @override
  UserProfile build() => const UserProfile();

  void update(UserProfile profile) => state = profile;

  Future<void> saveLocal(UserProfile profile) async {
    state = profile;
    final prefs = ref.read(sharedPreferencesProvider);
    await prefs.setBool(AppConstants.keyProfileSetupDone, true);
  }

  /// Saves locally and syncs preferences to backend if logged in.
  Future<void> saveAndSync(UserProfile profile) async {
    await saveLocal(profile);
    final repo = ref.read(userRepositoryProvider);
    if (repo == null) return;
    try {
      // Sync display_name to /me
      if (profile.name.isNotEmpty) {
        await repo.patchMe({'display_name': profile.name});
        final prefs = ref.read(sharedPreferencesProvider);
        await prefs.setString(AppConstants.keyDisplayName, profile.name);
      }
      // Sync dietary preferences
      await repo.updatePreferences({
        'dietary_preference': profile.dietaryPreference.name,
        'health_goals': profile.healthGoals.map((g) => g.name).toList(),
        'avoid_ingredients': profile.avoidIngredients,
        'language': profile.language,
      });
    } catch (_) {
      // Sync failure is non-fatal — local profile is already saved
    }
  }
}

final userProfileProvider =
    NotifierProvider<UserProfileNotifier, UserProfile>(UserProfileNotifier.new);
