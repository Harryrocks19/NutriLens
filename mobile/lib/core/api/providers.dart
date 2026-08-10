import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/user_profile.dart';
import '../utils/app_constants.dart';

// ── SharedPreferences provider ───────────────────────────────
final sharedPreferencesProvider = Provider<SharedPreferences>((ref) {
  throw UnimplementedError('Override in ProviderScope');
});

// ── Onboarding state ─────────────────────────────────────────
final onboardingDoneProvider = Provider<bool>((ref) {
  final prefs = ref.watch(sharedPreferencesProvider);
  return prefs.getBool(AppConstants.keyOnboardingDone) ?? false;
});

// ── Profile setup state ──────────────────────────────────────
final profileSetupDoneProvider = Provider<bool>((ref) {
  final prefs = ref.watch(sharedPreferencesProvider);
  return prefs.getBool(AppConstants.keyProfileSetupDone) ?? false;
});

// ── User profile notifier ────────────────────────────────────
class UserProfileNotifier extends Notifier<UserProfile> {
  @override
  UserProfile build() => const UserProfile();

  void update(UserProfile profile) => state = profile;

  Future<void> saveAndComplete(UserProfile profile, WidgetRef ref) async {
    state = profile;
    final prefs = ref.read(sharedPreferencesProvider);
    await prefs.setBool(AppConstants.keyProfileSetupDone, true);
  }
}

final userProfileProvider =
    NotifierProvider<UserProfileNotifier, UserProfile>(UserProfileNotifier.new);
