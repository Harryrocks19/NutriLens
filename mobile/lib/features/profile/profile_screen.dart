import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/api/providers.dart';
import '../../core/models/user_profile.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/router.dart';

class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  static const _dietLabels = {
    DietaryPreference.none: 'No preference',
    DietaryPreference.vegetarian: 'Vegetarian',
    DietaryPreference.vegan: 'Vegan',
    DietaryPreference.glutenFree: 'Gluten-free',
    DietaryPreference.dairyFree: 'Dairy-free',
  };

  static const _goalLabels = {
    HealthGoal.weightLoss: 'Weight loss',
    HealthGoal.muscleGain: 'Muscle gain',
    HealthGoal.heartHealth: 'Heart health',
    HealthGoal.diabetesFriendly: 'Diabetes-friendly',
    HealthGoal.lowSodium: 'Low sodium',
  };

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final profile = ref.watch(userProfileProvider);
    final cachedName = ref.watch(cachedDisplayNameProvider);
    final cachedEmail = ref.watch(cachedEmailProvider);

    final displayName = profile.name.isNotEmpty
        ? profile.name
        : (cachedName ?? 'Your Profile');

    return Scaffold(
      appBar: AppBar(title: const Text('Profile')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          // Avatar + name
          Center(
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
                  displayName,
                  style: const TextStyle(
                      fontSize: 20, fontWeight: FontWeight.w700),
                ),
                if (cachedEmail != null) ...[
                  const SizedBox(height: 4),
                  Text(
                    cachedEmail,
                    style: TextStyle(color: Colors.grey[600], fontSize: 13),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 28),

          // Dietary preference
          _SectionHeader(title: 'Dietary Preference'),
          const SizedBox(height: 8),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Text(
                _dietLabels[profile.dietaryPreference] ?? 'No preference',
                style: const TextStyle(fontSize: 15),
              ),
            ),
          ),
          const SizedBox(height: 16),

          // Health goals
          _SectionHeader(title: 'Health Goals'),
          const SizedBox(height: 8),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: profile.healthGoals.isEmpty
                  ? Text('None set',
                      style: TextStyle(color: Colors.grey[600]))
                  : Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: profile.healthGoals
                          .map((g) => Chip(
                                label: Text(_goalLabels[g] ?? g.name),
                                backgroundColor: AppColors.primaryContainer,
                              ))
                          .toList(),
                    ),
            ),
          ),
          const SizedBox(height: 16),

          // Avoid list
          _SectionHeader(title: 'Ingredients to Avoid'),
          const SizedBox(height: 8),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: profile.avoidIngredients.isEmpty
                  ? Text('None set',
                      style: TextStyle(color: Colors.grey[600]))
                  : Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: profile.avoidIngredients
                          .map((i) => Chip(label: Text(i)))
                          .toList(),
                    ),
            ),
          ),
          const SizedBox(height: 28),

          FilledButton.icon(
            onPressed: () => context.go(Routes.profileSetup),
            icon: const Icon(Icons.edit_outlined),
            label: const Text('Edit Profile'),
          ),
          const SizedBox(height: 12),

          FilledButton.icon(
            onPressed: () async {
              await ref.read(authProvider.notifier).logout();
              if (context.mounted) context.go(Routes.login);
            },
            icon: const Icon(Icons.logout),
            label: const Text('Sign out'),
            style: FilledButton.styleFrom(
              backgroundColor: AppColors.error,
            ),
          ),
        ],
      ),
    );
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
