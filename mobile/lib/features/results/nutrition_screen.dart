import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/providers.dart';
import '../../core/models/product.dart';
import '../../core/theme/app_theme.dart';

class NutritionScreen extends ConsumerStatefulWidget {
  final String productId;

  const NutritionScreen({super.key, required this.productId});

  @override
  ConsumerState<NutritionScreen> createState() => _NutritionScreenState();
}

class _NutritionScreenState extends ConsumerState<NutritionScreen> {
  bool _loading = false;
  ProductNutrition? _nutrition;
  String? _error;
  bool _per100g = true;

  @override
  void initState() {
    super.initState();
    _loadNutrition();
  }

  Future<void> _loadNutrition() async {
    setState(() => _loading = true);
    final repo = ref.read(productRepositoryProvider);
    if (repo == null) {
      setState(() {
        _loading = false;
        _error = 'Not authenticated.';
      });
      return;
    }
    try {
      final nutrition = await repo.getNutrition(widget.productId);
      if (!mounted) return;
      setState(() {
        _nutrition = nutrition;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = e.toString();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Nutrition Facts')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Icon(Icons.error_outline,
                          size: 64, color: AppColors.error),
                      const SizedBox(height: 16),
                      Text(_error!,
                          textAlign: TextAlign.center,
                          style: TextStyle(color: AppColors.error)),
                      const SizedBox(height: 16),
                      FilledButton(onPressed: _loadNutrition,
                          child: const Text('Retry')),
                    ],
                  ),
                )
              : _nutrition == null
                  ? const Center(child: Text('No nutrition data available.'))
                  : SingleChildScrollView(
                      padding: const EdgeInsets.all(20),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text('View Basis',
                                  style: TextStyle(fontSize: 14,
                                      fontWeight: FontWeight.w600,
                                      color: AppColors.textSecondary)),
                              const SizedBox(width: 8),
                              ToggleButtons(
                                isSelected: [_per100g, !_per100g],
                                onPressed: (index) =>
                                    setState(() => _per100g = index == 0),
                                children: [
                                  const Padding(
                                      padding: EdgeInsets.symmetric(
                                          horizontal: 16),
                                      child: Text('Per 100g',
                                          style: TextStyle(fontSize: 12)),
                                  ),
                                  const Padding(
                                      padding: EdgeInsets.symmetric(
                                          horizontal: 16),
                                      child: Text('Per Serving',
                                          style: TextStyle(fontSize: 12)),
                                  ),
                                ],
                              ),
                            ],
                          ),
                          const SizedBox(height: 24),
                          _nutritionRow('Energy',
                              '${_nutrition!.energyKcal?.toStringAsFixed(0)} kcal',
                              _getTrafficLight('energy',
                                  _nutrition!.energyKcal ?? 0)),
                          const SizedBox(height: 8),
                          _nutritionRow('Total Fat',
                              '${_nutrition!.totalFatG?.toStringAsFixed(1)} g',
                              _getTrafficLight('totalFat',
                                  _nutrition!.totalFatG ?? 0)),
                          const SizedBox(height: 6),
                          _nutritionRow('Saturated Fat',
                              '${_nutrition!.saturatedFatG!.toStringAsFixed(1)} g',
                              _getTrafficLight('satFat', _nutrition!.saturatedFatG!)),
                          const SizedBox(height: 6),
                          _nutritionRow('Trans Fat',
                              '${_nutrition!.transFatG?.toStringAsFixed(1)} g',
                              null),
                          const SizedBox(height: 6),
                          _nutritionRow('Total Carbs',
                              '${_nutrition!.totalCarbsG!.toStringAsFixed(1)} g',
                              _getTrafficLight('totalCarbs', _nutrition!.totalCarbsG!)),
                          const SizedBox(height: 6),
                          _nutritionRow('Sugar',
                              '${_nutrition!.sugarG!.toStringAsFixed(1)} g',
                              _getTrafficLight('sugar', _nutrition!.sugarG!)),
                          const SizedBox(height: 6),
                          _nutritionRow('Dietary Fibre',
                              '${_nutrition!.dietaryFibreG!.toStringAsFixed(1)} g',
                              _getTrafficLight('fibre', _nutrition!.dietaryFibreG!)),
                          const SizedBox(height: 6),
                          _nutritionRow('Protein',
                              '${_nutrition!.proteinG!.toStringAsFixed(1)} g',
                              _getTrafficLight('protein', _nutrition!.proteinG!)),
                          const SizedBox(height: 6),
                          _nutritionRow('Sodium',
                              '${_nutrition!.sodiumMg!.toStringAsFixed(0)} mg',
                              _getTrafficLight('sodium', _nutrition!.sodiumMg!)),
                        ],
                      ),
                    ),
    );
  }

  Widget _nutritionRow(String label, String value, Color? color) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: TextStyle(fontSize: 14,
              color: AppColors.textSecondary)),
          Text(value, style: TextStyle(fontSize: 14,
              fontWeight: FontWeight.w600,
              color: AppColors.textPrimary)),
          if (color != null)
            Container(
              width: 12,
              height: 12,
              decoration: BoxDecoration(
                color: color,
                borderRadius: BorderRadius.circular(6),
              ),
            ),
        ],
      ),
    );
  }

  Color? _getTrafficLight(String nutrient, double value) {
    switch (nutrient) {
      case 'energy':
        if (value <= 400) return AppColors.scoreGood;
        if (value <= 800) return AppColors.scoreMedium;
        return AppColors.scorePoor;
      case 'totalFat':
        if (value <= 3) return AppColors.scoreGood;
        if (value <= 17.5) return AppColors.scoreMedium;
        return AppColors.scorePoor;
      case 'satFat':
        if (value <= 1.5) return AppColors.scoreGood;
        if (value <= 5) return AppColors.scoreMedium;
        return AppColors.scorePoor;
      case 'totalCarbs':
        if (value <= 30) return AppColors.scoreGood;
        if (value <= 75) return AppColors.scoreMedium;
        return AppColors.scorePoor;
      case 'sugar':
        if (value <= 5) return AppColors.scoreGood;
        if (value <= 22.5) return AppColors.scoreMedium;
        return AppColors.scorePoor;
      case 'fibre':
        if (value >= 6) return AppColors.scoreGood;
        if (value >= 3) return AppColors.scoreMedium;
        return AppColors.scorePoor;
      case 'protein':
        if (value >= 10) return AppColors.scoreGood;
        if (value >= 5) return AppColors.scoreMedium;
        return AppColors.scorePoor;
      case 'sodium':
        if (value <= 120) return AppColors.scoreGood;
        if (value <= 400) return AppColors.scoreMedium;
        return AppColors.scorePoor;
      default:
        return null;
    }
  }
}
