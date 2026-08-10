enum DietaryPreference { none, vegetarian, vegan, glutenFree, dairyFree }

enum HealthGoal { none, weightLoss, muscleGain, heartHealth, diabetesFriendly, lowSodium }

class UserProfile {
  const UserProfile({
    this.name = '',
    this.dietaryPreference = DietaryPreference.none,
    this.healthGoals = const [],
    this.avoidIngredients = const [],
    this.language = 'en',
  });

  final String name;
  final DietaryPreference dietaryPreference;
  final List<HealthGoal> healthGoals;
  final List<String> avoidIngredients;
  final String language;

  bool get isComplete => name.isNotEmpty;

  UserProfile copyWith({
    String? name,
    DietaryPreference? dietaryPreference,
    List<HealthGoal>? healthGoals,
    List<String>? avoidIngredients,
    String? language,
  }) {
    return UserProfile(
      name: name ?? this.name,
      dietaryPreference: dietaryPreference ?? this.dietaryPreference,
      healthGoals: healthGoals ?? this.healthGoals,
      avoidIngredients: avoidIngredients ?? this.avoidIngredients,
      language: language ?? this.language,
    );
  }
}
