import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/api/providers.dart';
import '../../core/models/user_profile.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/router.dart';

class BackendProfileData {
  const BackendProfileData({required this.user, required this.prefs});
  final Map<String, dynamic> user;
  final Map<String, dynamic> prefs;
}

final backendProfileProvider = FutureProvider<BackendProfileData>((ref) async {
  final repo = ref.read(userRepositoryProvider);
  if (repo == null) throw Exception('Not authenticated');
  final results = await Future.wait([
    repo.getMe(),
    repo.getPreferences(),
  ]);
  return BackendProfileData(
    user: results[0],
    prefs: results[1],
  );
});

class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  static const _dietLabels = {
    DietaryPreference.none: 'No preference',
    DietaryPreference.vegetarian: 'Vegetarian',
    DietaryPreference.vegan: 'Vegan',
    DietaryPreference.glutenFree: 'Gluten-free',
    DietaryPreference.dairyFree: 'Dairy-free',
  };

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final profile = ref.watch(userProfileProvider);
    final backend = ref.watch(backendProfileProvider);
    final cachedName = ref.watch(cachedDisplayNameProvider);
    final cachedEmail = ref.watch(cachedEmailProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Profile')),
      body: backend.when(
        data: (data) {
          final displayName = data.user['display_name'] != null
              ? data.user['display_name'] as String
              : (profile.name.isNotEmpty
                  ? profile.name
                  : (cachedName ?? 'Your Profile'));
          final email = data.user['email'] != null
              ? data.user['email'] as String
              : cachedEmail;
          final dietPref = data.prefs['dietary_preference'];
          final diet = dietPref != null
              ? _dietLabelFor(dietPref.toString())
              : (_dietLabels[profile.dietaryPreference] ?? 'No preference');
          final backendGoals = data.prefs['health_goals'] as List<dynamic>? ?? [];
          final backendAvoid =
              data.prefs['avoid_ingredients'] as List<dynamic>? ?? [];

          return ListView(
            padding: const EdgeInsets.all(20),
            children: [
              _buildHeader(displayName, email),
              const SizedBox(height: 28),
              _buildDietSection(diet),
              const SizedBox(height: 16),
              _buildGoalsSection(backendGoals),
              const SizedBox(height: 16),
              _buildAvoidSection(backendAvoid),
              const SizedBox(height: 28),
              _buildEditButton(context),
              const SizedBox(height: 12),
              _buildLogoutButton(context, ref),
            ],
          );
        },
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (_, _) => const Center(child: Text('Failed to load profile.')),
      ),
    );
  }

  Widget _buildHeader(String name, String? email) {
    return Center(
      child: Column(
        children: [
          CircleAvatar(
            radius: 36,
            backgroundColor: AppColors.primaryContainer,
            child: const Icon(Icons.person_rounded,
                size: 40, color: AppColors.primary),
          ),
          const SizedBox(height: 12),
          Text(
            name,
            style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
          ),
          if (email != null) ...[
            const SizedBox(height: 4),
            Text(
              email,
              style: TextStyle(color: Colors.grey[600], fontSize: 13),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildDietSection(String diet) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _SectionHeader(title: 'Dietary Preference'),
        const SizedBox(height: 8),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Text(diet, style: const TextStyle(fontSize: 15)),
          ),
        ),
      ],
    );
  }

  Widget _buildGoalsSection(List<dynamic> goals) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _SectionHeader(title: 'Health Goals'),
        const SizedBox(height: 8),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: goals.isEmpty
                ? Text('None set', style: TextStyle(color: Colors.grey[600]))
                : Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: goals
                        .map((g) => Chip(
                              label: Text(_goalLabelFor(g.toString())),
                              backgroundColor: AppColors.primaryContainer,
                            ))
                        .toList(),
                  ),
          ),
        ),
      ],
    );
  }

  Widget _buildAvoidSection(List<dynamic> avoid) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _SectionHeader(title: 'Ingredients to Avoid'),
        const SizedBox(height: 8),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: avoid.isEmpty
                ? Text('None set', style: TextStyle(color: Colors.grey[600]))
                : Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: avoid
                        .map((i) => Chip(label: Text(i.toString())))
                        .toList(),
                  ),
          ),
        ),
      ],
    );
  }

  Widget _buildEditButton(BuildContext context) {
    return FilledButton.icon(
      onPressed: () => context.go(Routes.profileSetup),
      icon: const Icon(Icons.edit_outlined),
      label: const Text('Edit Profile'),
    );
  }

  Widget _buildLogoutButton(BuildContext context, WidgetRef ref) {
    return FilledButton.icon(
      onPressed: () async {
        await ref.read(authProvider.notifier).logout();
        if (context.mounted) context.go(Routes.login);
      },
      icon: const Icon(Icons.logout),
      label: const Text('Sign out'),
      style: FilledButton.styleFrom(
        backgroundColor: AppColors.error,
      ),
    );
  }

  String _dietLabelFor(String value) {
    switch (value) {
      case 'vegetarian': return 'Vegetarian';
      case 'vegan': return 'Vegan';
      case 'glutenFree': return 'Gluten-free';
      case 'dairyFree': return 'Dairy-free';
      default: return 'No preference';
    }
  }

  String _goalLabelFor(String value) {
    switch (value) {
      case 'weightLoss': return 'Weight loss';
      case 'muscleGain': return 'Muscle gain';
      case 'heartHealth': return 'Heart health';
      case 'diabetesFriendly': return 'Diabetes-friendly';
      case 'lowSodium': return 'Low sodium';
      default: return value;
    }
  }
}

class _SectionHeader extends StatelessWidget {
  const _SectionHeader({required this.title});
  final String title;

  @override
  Widget build(BuildContext context) {
    return Text(title,
        style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600));
  }
}
