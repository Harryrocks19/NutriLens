import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/api/providers.dart';
import '../../core/models/user_profile.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/app_constants.dart';
import '../../core/utils/router.dart';

class ProfileSetupScreen extends ConsumerStatefulWidget {
  const ProfileSetupScreen({super.key});

  @override
  ConsumerState<ProfileSetupScreen> createState() => _ProfileSetupScreenState();
}

class _ProfileSetupScreenState extends ConsumerState<ProfileSetupScreen> {
  final _nameCtrl = TextEditingController();
  DietaryPreference _diet = DietaryPreference.none;
  final Set<HealthGoal> _goals = {};
  final _avoidCtrl = TextEditingController();
  final List<String> _avoidList = [];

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

  Future<void> _skip() async {
    final prefs = ref.read(sharedPreferencesProvider);
    await prefs.setBool(AppConstants.keyProfileSetupDone, true);
    if (mounted) context.go(Routes.home);
  }

  Future<void> _save() async {
    final profile = UserProfile(
      name: _nameCtrl.text.trim(),
      dietaryPreference: _diet,
      healthGoals: _goals.toList(),
      avoidIngredients: _avoidList,
    );
    ref.read(userProfileProvider.notifier).update(profile);
    final prefs = ref.read(sharedPreferencesProvider);
    await prefs.setBool(AppConstants.keyProfileSetupDone, true);
    if (mounted) context.go(Routes.home);
  }

  void _addAvoid() {
    final val = _avoidCtrl.text.trim();
    if (val.isNotEmpty && !_avoidList.contains(val)) {
      setState(() => _avoidList.add(val));
      _avoidCtrl.clear();
    }
  }

  @override
  void dispose() {
    _nameCtrl.dispose();
    _avoidCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Your Food Profile')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Tell NutriLens about yourself so it can personalise results.',
                style: TextStyle(color: Colors.grey[600])),
            const SizedBox(height: 24),

            // Name
            Text('Your name (optional)', style: theme.textTheme.labelLarge),
            const SizedBox(height: 8),
            TextField(
              controller: _nameCtrl,
              decoration: const InputDecoration(hintText: 'e.g. Priya'),
            ),
            const SizedBox(height: 24),

            // Dietary preference
            Text('Dietary preference', style: theme.textTheme.labelLarge),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: DietaryPreference.values.map((d) {
                final selected = _diet == d;
                return FilterChip(
                  label: Text(_dietLabels[d]!),
                  selected: selected,
                  onSelected: (_) => setState(() => _diet = d),
                  selectedColor: AppColors.primaryContainer,
                  checkmarkColor: AppColors.primary,
                );
              }).toList(),
            ),
            const SizedBox(height: 24),

            // Health goals
            Text('Health goals', style: theme.textTheme.labelLarge),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: HealthGoal.values.map((g) {
                final selected = _goals.contains(g);
                return FilterChip(
                  label: Text(_goalLabels[g]!),
                  selected: selected,
                  onSelected: (v) => setState(() => v ? _goals.add(g) : _goals.remove(g)),
                  selectedColor: AppColors.primaryContainer,
                  checkmarkColor: AppColors.primary,
                );
              }).toList(),
            ),
            const SizedBox(height: 24),

            // Avoid ingredients
            Text('Ingredients to avoid', style: theme.textTheme.labelLarge),
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _avoidCtrl,
                    decoration: const InputDecoration(hintText: 'e.g. MSG, palm oil'),
                    onSubmitted: (_) => _addAvoid(),
                  ),
                ),
                const SizedBox(width: 8),
                IconButton.filled(
                  onPressed: _addAvoid,
                  icon: const Icon(Icons.add),
                ),
              ],
            ),
            if (_avoidList.isNotEmpty) ...[
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: _avoidList
                    .map((item) => Chip(
                          label: Text(item),
                          onDeleted: () => setState(() => _avoidList.remove(item)),
                          deleteIconColor: AppColors.error,
                        ))
                    .toList(),
              ),
            ],
            const SizedBox(height: 40),

            FilledButton(
              onPressed: _save,
              child: const Text('Save & Continue'),
            ),
            const SizedBox(height: 12),
            OutlinedButton(
              onPressed: _skip,
              child: const Text('Skip for now'),
            ),
          ],
        ),
      ),
    );
  }
}
