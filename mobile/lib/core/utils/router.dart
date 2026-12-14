import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../api/providers.dart';
import '../../features/auth/splash_screen.dart';
import '../../features/auth/onboarding_screen.dart';
import '../../features/auth/profile_setup_screen.dart';
import '../../features/auth/login_screen.dart';
import '../../features/auth/register_screen.dart';
import '../../features/home/home_screen.dart';
import '../../features/scan/scan_screen.dart';
import '../../features/scan/product_detail_screen.dart';
import '../../features/history/history_detail_screen.dart';
import '../../features/history/history_screen.dart';
import '../../features/profile/profile_screen.dart';
import '../../features/results/ocr_review_screen.dart';
import '../../features/results/alternatives_screen.dart';
import '../../features/results/explanation_screen.dart';
import '../../features/results/compare_screen.dart';
import '../../features/results/ingredient_analysis_screen.dart';
import '../../features/results/ingredient_detail_screen.dart';
import '../../features/results/result_screen.dart';
import '../../features/results/personal_suitability_screen.dart';
import '../../features/results/why_screen.dart';
import '../../shared/widgets/app_shell.dart';

class Routes {
  Routes._();
  static const splash = '/';
  static const onboarding = '/onboarding';
  static const login = '/login';
  static const register = '/register';
  static const profileSetup = '/profile-setup';
  static const home = '/home';
  static const scan = '/scan';
  static const productDetail = '/product';
  static const ocrReview = '/ocr-review';
  static const ingredientDetail = '/ingredient-detail';
  static const ingredientAnalysis = '/ingredient-analysis';
  static const result = '/result';
  static const why = '/why';
  static const alternatives = '/alternatives';
  static const compare = '/compare';
  static const explanation = '/explanation';
  static const personalSuitability = '/personal-suitability';
  static const historyDetail = '/history-detail';
  static const history = '/history';
  static const profile = '/profile';
}

final routerProvider = Provider<GoRouter>((ref) {
  final onboardingDone = ref.watch(onboardingDoneProvider);
  final isLoggedIn = ref.watch(isLoggedInProvider);
  final profileDone = ref.watch(profileSetupDoneProvider);

  return GoRouter(
    initialLocation: Routes.splash,
    debugLogDiagnostics: false,
    redirect: (context, state) {
      final loc = state.matchedLocation;

      // Always allow splash through
      if (loc == Routes.splash) return null;

      // Onboarding must come first
      if (!onboardingDone) {
        if (loc == Routes.onboarding) return null;
        return Routes.onboarding;
      }

      // After onboarding, must be logged in
      final publicRoutes = [Routes.login, Routes.register];
      if (!isLoggedIn) {
        if (publicRoutes.contains(loc)) return null;
        return Routes.login;
      }

      // Logged in but profile not set up
      if (!profileDone) {
        if (loc == Routes.profileSetup) return null;
        return Routes.profileSetup;
      }

      // Logged-in users should not see auth screens
      if (publicRoutes.contains(loc)) return Routes.home;

      return null;
    },
    routes: [
      GoRoute(
        path: Routes.splash,
        builder: (context, state) => const SplashScreen(),
      ),
      GoRoute(
        path: Routes.onboarding,
        builder: (context, state) => const OnboardingScreen(),
      ),
      GoRoute(
        path: Routes.login,
        builder: (context, state) => const LoginScreen(),
      ),
      GoRoute(
        path: Routes.register,
        builder: (context, state) => const RegisterScreen(),
      ),
      GoRoute(
        path: Routes.profileSetup,
        builder: (context, state) => const ProfileSetupScreen(),
      ),
      GoRoute(
        path: Routes.productDetail,
        builder: (context, state) => const ProductDetailScreen(),
      ),
      GoRoute(
        path: Routes.ocrReview,
        builder: (context, state) {
          final scanId = state.uri.queryParameters['scanId'] ?? '';
          return OcrReviewScreen(scanId: scanId);
        },
      ),
      GoRoute(
        path: Routes.ingredientDetail,
        builder: (context, state) {
          final ingredientId = state.uri.queryParameters['id'] ?? '';
          return IngredientDetailScreen(ingredientId: ingredientId);
        },
      ),
      GoRoute(
        path: Routes.ingredientAnalysis,
        builder: (context, state) {
          final scanId = state.uri.queryParameters['scanId'] ?? '';
          return IngredientAnalysisScreen(scanId: scanId);
        },
      ),
      GoRoute(
        path: Routes.result,
        builder: (context, state) {
          final scanId = state.uri.queryParameters['scanId'] ?? '';
          return ResultScreen(scanId: scanId);
        },
      ),
      GoRoute(
        path: Routes.why,
        builder: (context, state) {
          final reasonsParam = state.uri.queryParameters['reasons'] ?? '';
          final reasons = <Map<String, dynamic>>[];
          if (reasonsParam.isNotEmpty) {
            for (final r in reasonsParam.split('|||')) {
              final parts = r.split(':');
              if (parts.length >= 2) {
                reasons.add({
                  'reason_code': parts[0],
                  'explanation': parts[1],
                });
              }
            }
          }
          return WhyScreen(reasons: reasons);
        },
      ),
      GoRoute(
        path: Routes.alternatives,
        builder: (context, state) {
          final sourceProductId = state.uri.queryParameters['sourceProductId'] ?? '';
          return AlternativesScreen(sourceProductId: sourceProductId);
        },
      ),
      GoRoute(
        path: Routes.compare,
        builder: (context, state) {
          final productAId = state.uri.queryParameters['productAId'] ?? '';
          final productBId = state.uri.queryParameters['productBId'] ?? '';
          return CompareScreen(productAId: productAId, productBId: productBId);
        },
      ),
      GoRoute(
        path: Routes.historyDetail,
        builder: (context, state) {
          final scanId = state.uri.queryParameters['scanId'] ?? '';
          return HistoryDetailScreen(scanId: scanId);
        },
      ),
      GoRoute(
        path: Routes.explanation,
        builder: (context, state) {
          final scanId = state.uri.queryParameters['scanId'] ?? '';
          return ExplanationScreen(scanId: scanId);
        },
      ),
      GoRoute(
        path: Routes.personalSuitability,
        builder: (context, state) {
          final productId = state.uri.queryParameters['productId'] ?? '';
          return PersonalSuitabilityScreen(productId: productId);
        },
      ),
      ShellRoute(
        builder: (context, state, child) => AppShell(child: child),
        routes: [
          GoRoute(
            path: Routes.home,
            builder: (context, state) => const HomeScreen(),
          ),
          GoRoute(
            path: Routes.scan,
            builder: (context, state) => const ScanScreen(),
          ),
          GoRoute(
            path: Routes.history,
            builder: (context, state) => const HistoryScreen(),
          ),
          GoRoute(
            path: Routes.profile,
            builder: (context, state) => const ProfileScreen(),
          ),
        ],
      ),
    ],
  );
});
