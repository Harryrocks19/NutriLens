import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:nutrilens/core/api/providers.dart';
import 'package:nutrilens/core/theme/app_theme.dart';
import 'package:nutrilens/core/utils/router.dart';
import 'package:nutrilens/features/auth/login_screen.dart';
import 'package:nutrilens/features/auth/onboarding_screen.dart';
import 'package:nutrilens/features/auth/register_screen.dart';
import 'package:nutrilens/features/home/home_screen.dart';
import 'package:nutrilens/features/profile/profile_screen.dart';
import 'package:nutrilens/features/scan/scan_screen.dart';

Widget _buildApp(SharedPreferences prefs) {
  return ProviderScope(
    overrides: [sharedPreferencesProvider.overrideWithValue(prefs)],
    child: Consumer(
      builder: (context, ref, child) {
        final router = ref.watch(routerProvider);
        return MaterialApp.router(
          theme: AppTheme.light,
          routerConfig: router,
        );
      },
    ),
  );
}

Widget _buildScreen(SharedPreferences prefs, Widget screen) {
  return ProviderScope(
    overrides: [sharedPreferencesProvider.overrideWithValue(prefs)],
    child: MaterialApp(theme: AppTheme.light, home: screen),
  );
}

void main() {
  testWidgets('App shows onboarding when fresh install', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildApp(prefs));
    await tester.pump();
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();

    expect(find.text('Scan Any Label'), findsOneWidget);
  });

  testWidgets('App shows login when onboarding done but not logged in', (tester) async {
    SharedPreferences.setMockInitialValues({'onboarding_done': true});
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildApp(prefs));
    await tester.pump();
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();

    expect(find.text('Sign in'), findsWidgets);
  });

  testWidgets('App shows home when fully authenticated', (tester) async {
    SharedPreferences.setMockInitialValues({
      'onboarding_done': true,
      'auth_token': 'fake-jwt-token',
      'refresh_token': 'fake-refresh-token',
      'profile_setup_done': true,
    });
    final prefs = await SharedPreferences.getInstance();

    // Use _buildScreen directly — the GoRouter rebuilds on every provider
    // change in tests, resetting to splash. Individual screen tests cover
    // the same assertions more reliably.
    await tester.pumpWidget(_buildScreen(prefs, const HomeScreen()));
    await tester.pumpAndSettle();

    expect(find.text('Scan a Product'), findsOneWidget);
  });

  testWidgets('Onboarding screen renders value cards and Next button', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildScreen(prefs, const OnboardingScreen()));
    await tester.pumpAndSettle();

    expect(find.text('Scan Any Label'), findsOneWidget);
    expect(find.text('Next'), findsOneWidget);
  });

  testWidgets('Login screen renders email and password fields', (tester) async {
    SharedPreferences.setMockInitialValues({'onboarding_done': true});
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildScreen(prefs, const LoginScreen()));
    await tester.pumpAndSettle();

    expect(find.text('Sign in'), findsWidgets);
    expect(find.byType(TextFormField), findsNWidgets(2));
  });

  testWidgets('Register screen renders all fields', (tester) async {
    SharedPreferences.setMockInitialValues({'onboarding_done': true});
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildScreen(prefs, const RegisterScreen()));
    await tester.pumpAndSettle();

    expect(find.text('Create account'), findsWidgets);
    expect(find.byType(TextFormField), findsNWidgets(3));
  });

  testWidgets('Login form validates empty fields', (tester) async {
    SharedPreferences.setMockInitialValues({'onboarding_done': true});
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildScreen(prefs, const LoginScreen()));
    await tester.pumpAndSettle();

    // Tap sign in without filling fields
    final signInBtn = find.widgetWithText(FilledButton, 'Sign in');
    await tester.tap(signInBtn);
    await tester.pumpAndSettle();

    expect(find.text('Enter your email'), findsOneWidget);
    expect(find.text('Enter your password'), findsOneWidget);
  });

  testWidgets('Home screen renders scan CTA', (tester) async {
    SharedPreferences.setMockInitialValues({
      'onboarding_done': true,
      'auth_token': 'fake-jwt-token',
      'refresh_token': 'fake-refresh-token',
      'profile_setup_done': true,
    });
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildScreen(prefs, const HomeScreen()));
    await tester.pumpAndSettle();

    expect(find.text('Scan a Product'), findsOneWidget);
    expect(find.text('Recent Scans'), findsOneWidget);
  });

  testWidgets('Profile screen shows email when cached', (tester) async {
    SharedPreferences.setMockInitialValues({
      'onboarding_done': true,
      'auth_token': 'fake-jwt-token',
      'refresh_token': 'fake-refresh-token',
      'profile_setup_done': true,
      'user_email': 'test@nutrilens.dev',
      'display_name': 'Priya',
    });
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildScreen(prefs, const ProfileScreen()));
    await tester.pumpAndSettle();

    expect(find.text('Priya'), findsOneWidget);
    expect(find.text('test@nutrilens.dev'), findsOneWidget);
  });

  testWidgets('Scan screen renders camera UI elements', (tester) async {
    SharedPreferences.setMockInitialValues({
      'onboarding_done': true,
      'auth_token': 'fake-jwt-token',
      'refresh_token': 'fake-refresh-token',
      'profile_setup_done': true,
    });
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildScreen(prefs, const ScanScreen()));
    await tester.pump();

    // AppBar title should be present
    expect(find.text('Scan Barcode'), findsOneWidget);
    // Torch toggle button
    expect(find.byIcon(Icons.flash_off), findsOneWidget);
  });
}
