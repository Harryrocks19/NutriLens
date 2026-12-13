/// App-wide string constants for i18n readiness.
/// Wrap these with Intl or a localization delegate in a later phase.
class AppStrings {
  // Greeting
  static String greeting(String name) => 'Hi, $name!';
  static String welcomeGuest() => 'Welcome!';

  // Subtitle
  static String scanPrompt() => 'Scan a product to get started.';

  // CTA
  static String scanProduct() => 'Scan a Product';
  static String barcodeLabel() => 'Barcode or food label';

  // Profile
  static String yourProfile() => 'Your Profile';
  static String profileSetUp() => 'Profile set up';
  static String completeProfile() => 'Complete your profile for personalised results';

  // Recent Scans
  static String recentScans() => 'Recent Scans';
  static String seeAll() => 'See all';
  static String noScansYet() => 'No scans yet';
  static String noScansSubtitle() => 'Your scan history will appear here.';
  static String unknownDate() => 'Unknown date';

  // Quick Actions
  static String compareProducts() => 'Compare Products';
  static String scanHistory() => 'Scan History';

  // Common
  static String retry() => 'Retry';
  static String notAuthenticated() => 'Not authenticated.';
  static String offlineMessage() => 'You appear to be offline. Some features may be limited.';
  static String errorPrefix() => 'Error:';

  // Navigation
  static String profile() => 'Profile';
  static String history() => 'History';
  static String alternatives() => 'Alternatives';
  static String scan() => 'Scan';

  // Scores
  static String scoreLabel(int score) => 'Score: $score/100';
}