import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:nutrilens/core/api/providers.dart';
import 'package:nutrilens/core/theme/app_theme.dart';
import 'package:nutrilens/core/utils/router.dart';
import 'package:nutrilens/features/auth/onboarding_screen.dart';
import 'package:nutrilens/features/home/home_screen.dart';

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
  testWidgets('App renders without crashing', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildApp(prefs));
    await tester.pump();
    await tester.pump(const Duration(seconds: 3));

    expect(find.byType(MaterialApp), findsOneWidget);
  });

  testWidgets('Onboarding screen renders value cards and Next button', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildScreen(prefs, const OnboardingScreen()));
    await tester.pumpAndSettle();

    expect(find.text('Scan Any Label'), findsOneWidget);
    expect(find.text('Next'), findsOneWidget);
  });

  testWidgets('Home screen renders scan CTA', (tester) async {
    SharedPreferences.setMockInitialValues({
      'onboarding_done': true,
      'profile_setup_done': true,
    });
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildScreen(prefs, const HomeScreen()));
    await tester.pumpAndSettle();

    expect(find.text('Scan a Product'), findsOneWidget);
    expect(find.text('Recent Scans'), findsOneWidget);
  });

  testWidgets('Full app navigates to home when setup complete', (tester) async {
    SharedPreferences.setMockInitialValues({
      'onboarding_done': true,
      'profile_setup_done': true,
    });
    final prefs = await SharedPreferences.getInstance();

    await tester.pumpWidget(_buildApp(prefs));
    await tester.pump();
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();

    expect(find.text('Scan a Product'), findsOneWidget);
  });
}
