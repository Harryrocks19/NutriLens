import 'package:flutter/material.dart';

import '../../core/models/ingredient.dart';
import '../../core/theme/app_theme.dart';

class IngredientCard extends StatelessWidget {
  const IngredientCard({super.key, required this.ingredient, this.onTap});

  final Ingredient ingredient;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final color = _ingredientColor(ingredient.type);
    final insBadge = ingredient.insCode != null
        ? Container(
            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
            decoration: BoxDecoration(
              color: color.withAlpha(30),
              borderRadius: BorderRadius.circular(4),
              border: Border.all(color: color.withAlpha(100)),
            ),
            child: Text(
              'INS ${ingredient.insCode}',
              style: TextStyle(
                fontSize: 11,
                color: color,
                fontWeight: FontWeight.w600,
              ),
            ),
          )
        : null;

    return Card(
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      ingredient.canonicalName,
                      style: const TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 15,
                      ),
                    ),
                  ),
                  insBadge ?? const SizedBox.shrink(),
                ],
              ),
              const SizedBox(height: 8),
              if (ingredient.function != null) ...[
                Text(
                  ingredient.function!,
                  style: TextStyle(
                    fontSize: 12,
                    color: Colors.grey[600],
                    fontStyle: FontStyle.italic,
                  ),
                ),
                const SizedBox(height: 8),
              ],
              if (ingredient.explanation != null) ...[
                Text(
                  ingredient.explanation!,
                  style: TextStyle(
                    fontSize: 13,
                    color: Colors.grey[700],
                    height: 1.4,
                  ),
                ),
                const SizedBox(height: 8),
              ],
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: color.withAlpha(20),
                      borderRadius: BorderRadius.circular(20),
                    ),
                    child: Text(
                      ingredient.type?.toUpperCase() ?? 'UNKNOWN',
                      style: TextStyle(
                        fontSize: 10,
                        color: color,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  const Spacer(),
                  if (onTap != null)
                    const Icon(
                      Icons.chevron_right,
                      size: 18,
                      color: AppColors.primary,
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Color _ingredientColor(String? type) {
    switch (type) {
      case 'natural': return AppColors.scoreGood;
      case 'additive': return AppColors.scoreMedium;
      case 'flagged': return AppColors.scorePoor;
      default: return Colors.grey;
    }
  }
}