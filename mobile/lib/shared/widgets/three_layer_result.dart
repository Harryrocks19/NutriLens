import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';

class ThreeLayerResult extends StatelessWidget {
  const ThreeLayerResult({super.key, required this.scores});

  final Map<String, double> scores;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(child: _scoreCard('Ingredient', scores['ingredient_score'] ?? 0)),
        const SizedBox(width: 12),
        Expanded(child: _scoreCard('Nutrition', scores['nutrition_score'] ?? 0)),
        const SizedBox(width: 12),
        Expanded(child: _scoreCard('Suitability', scores['suitability_score'] ?? 0)),
      ],
    );
  }

  Widget _scoreCard(String label, double score) {
    final color = _scoreColor(score);
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.textSecondary.withAlpha(60)),
      ),
      child: Column(
        children: [
          Text(
            label,
            style: const TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: AppColors.textSecondary,
            ),
          ),
          const SizedBox(height: 8),
          Text(
            score.toInt().toString(),
            style: TextStyle(
              fontSize: 24,
              fontWeight: FontWeight.w800,
              color: color,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            '/100',
            style: TextStyle(
              fontSize: 10,
              color: AppColors.textSecondary,
            ),
          ),
        ],
      ),
    );
  }

  Color _scoreColor(double score) {
    if (score >= 70) return AppColors.scoreGood;
    if (score >= 40) return AppColors.scoreMedium;
    return AppColors.scorePoor;
  }
}