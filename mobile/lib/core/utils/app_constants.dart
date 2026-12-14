class AppConstants {
  AppConstants._();

  static const appName = 'NutriLens';
  static const appTagline = 'See Beyond the Label.';

  // SharedPreferences keys
  static const keyOnboardingDone = 'onboarding_done';
  static const keyProfileSetupDone = 'profile_setup_done';
  static const keyAuthToken = 'auth_token';
  static const keyRefreshToken = 'refresh_token';
  static const keyDisplayName = 'display_name';
  static const keyUserEmail = 'user_email';

  // API — Override with --dart-define=API_BASE_URL=https://your-api.onrender.com
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8001', // Android emulator → host
  );
}
