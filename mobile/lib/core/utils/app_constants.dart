class AppConstants {
  AppConstants._();

  static const appName = 'NutriLens';
  static const appTagline = 'See Beyond the Label.';

  // SharedPreferences keys
  static const keyOnboardingDone = 'onboarding_done';
  static const keyProfileSetupDone = 'profile_setup_done';
  static const keyAuthToken = 'auth_token';

  // API
  static const apiBaseUrl = 'http://10.0.2.2:8000'; // Android emulator → host
}
