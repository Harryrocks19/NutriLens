import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/providers.dart';
import '../../core/utils/router.dart';
import '../../shared/widgets/nutrilens_logo.dart';

class SplashScreen extends ConsumerStatefulWidget {
  const SplashScreen({super.key});

  @override
  ConsumerState<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends ConsumerState<SplashScreen>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;
  late final Animation<double> _fade;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
        vsync: this, duration: const Duration(milliseconds: 800));
    _fade = CurvedAnimation(parent: _ctrl, curve: Curves.easeIn);
    _ctrl.forward();
    _navigate();
  }

  Future<void> _navigate() async {
    await Future.delayed(const Duration(milliseconds: 2000));
    if (!mounted) return;

    // Wait for secure storage to resolve the auth token (max 5 seconds)
    String? token;
    try {
      token = await ref.read(authTokenProvider.future).timeout(
        const Duration(seconds: 5),
        onTimeout: () => null,
      );
    } catch (_) {
      token = null;
    }
    final isLoggedIn = token != null;

    final onboardingDone = ref.read(onboardingDoneProvider);
    final profileDone = ref.read(profileSetupDoneProvider);

    if (!mounted) return;
    if (!onboardingDone) {
      context.go(Routes.onboarding);
    } else if (!isLoggedIn) {
      context.go(Routes.login);
    } else if (!profileDone) {
      context.go(Routes.profileSetup);
    } else {
      context.go(Routes.home);
    }
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: Center(
        child: FadeTransition(
          opacity: _fade,
          child: const NutriLensLogo(size: 88),
        ),
      ),
    );
  }
}
