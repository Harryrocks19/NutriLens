import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/providers.dart';
import '../../core/models/product.dart';
import '../../core/theme/app_theme.dart';
import '../../shared/widgets/action_label.dart';
import '../../shared/widgets/score_gauge.dart';
import '../../shared/widgets/three_layer_result.dart';

class ProductOverviewScreen extends ConsumerStatefulWidget {
  final String productId;

  const ProductOverviewScreen({super.key, required this.productId});

  @override
  ConsumerState<ProductOverviewScreen> createState() => _ProductOverviewScreenState();
}

class _ProductOverviewScreenState extends ConsumerState<ProductOverviewScreen> {
  bool _loading = false;
  Product? _product;
  ProductNutrition? _nutrition;
  List<ProductIngredient> _ingredients = [];
  String? _error;
  Map<String, dynamic>? _analysisResult;

  @override
  void initState() {
    super.initState();
    _loadProduct();
  }

  Future<void> _loadProduct() async {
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
      final results = await Future.wait([
        repo.getById(widget.productId),
        repo.getNutrition(widget.productId),
        repo.getIngredients(widget.productId),
      ]);
      if (!mounted) return;
      setState(() {
        _product = results[0] as Product;
        _nutrition = results[1] as ProductNutrition?;
        _ingredients = results[2] as List<ProductIngredient>;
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
      appBar: AppBar(title: const Text('Product Details')),
      body: _buildBody(),
    );
  }

  Widget _buildBody() {
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_error != null) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error_outline,
                size: 64, color: AppColors.error),
            const SizedBox(height: 16),
            Text(_error!,
                textAlign: TextAlign.center,
                style: const TextStyle(color: AppColors.error)),
            const SizedBox(height: 16),
            FilledButton(onPressed: _loadProduct,
                child: const Text('Retry')),
          ],
        ),
      );
    }
    if (_product == null) return const Center(child: Text('Product not found.'));

    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          _productHeader(context, _product!),
          const SizedBox(height: 24),
          if (_analysisResult != null) ...[
            ScoreGauge(
              score: _analysisResult!['overall_score'].toDouble(),
              size: 200,
            ),
            const SizedBox(height: 24),
            ActionLabel(
                label: _analysisResult!['action_label'] ?? 'Unknown'),
            const SizedBox(height: 24),
            ThreeLayerResult(
              scores: {
                'ingredient_score':
                    (_analysisResult!['ingredient_score'] ?? 0).toDouble(),
                'nutrition_score':
                    (_analysisResult!['nutrition_score'] ?? 0).toDouble(),
                'suitability_score':
                    (_analysisResult!['suitability_score'] ?? 0).toDouble(),
              },
            ),
          ],
          const SizedBox(height: 24),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton.icon(
              onPressed: () {
                context.go(
                  '/ingredient-analysis?scanId=${_analysisResult!['scan_id']}',
                );
              },
              icon: const Icon(Icons.restaurant_menu),
              label: const Text('View Ingredients'),
            ),
          ),
          const SizedBox(height: 24),
          if (_ingredients.isNotEmpty) ...[
            _ingredientsSection(),
            const SizedBox(height: 24),
          ],
          if (_nutrition != null) ...[
            _nutritionSection(),
          ],
        ],
      ),
    );
  }

  Widget _productHeader(BuildContext context, Product product) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 72,
                  height: 72,
                  decoration: BoxDecoration(
                    color: AppColors.primaryContainer,
                    borderRadius: BorderRadius.circular(16),
                  ),
                  child: const Icon(Icons.inventory_2_outlined,
                      size: 36, color: AppColors.primary),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (product.brand != null) ...[
                        Text(product.brand!,
                            style: TextStyle(
                                fontSize: 13,
                                color: Colors.grey[600],
                                fontWeight: FontWeight.w500)),
                      ],
                      Text(product.name,
                          style: const TextStyle(
                              fontSize: 20,
                              fontWeight: FontWeight.w800)),
                      const SizedBox(height: 4),
                      if (product.category != null)
                        Container(
                          padding: const EdgeInsets.symmetric(
                              horizontal: 10, vertical: 4),
                          decoration: BoxDecoration(
                            color: AppColors.primaryContainer,
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: Text(product.category!.name,
                              style: const TextStyle(
                                  fontSize: 12,
                                  color: AppColors.primary,
                                  fontWeight: FontWeight.w500)),
                        ),
                      if (product.barcode != null) ...[
                        const SizedBox(height: 4),
                        Text('Barcode: ${product.barcode}',
                            style: TextStyle(fontSize: 12,
                                color: Colors.grey[500])),
                      ],
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 20),
            Row(
              children: [
                Expanded(
                  child: _infoChip('INS Codes',
                      _ingredients.where((i) => i.insCode != null)
                          .map((i) => i.insCode!)
                          .join(', '),
                      'Additives'),
                ),
                Expanded(
                  child: _infoChip('Total Ingredients',
                      '${_ingredients.length}', 'Count'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _infoChip(String label, String value, String subtitle) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.grey[100],
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(value, style: const TextStyle(
              fontSize: 16, fontWeight: FontWeight.w700)),
          const SizedBox(height: 4),
          Text(subtitle,
              style: TextStyle(fontSize: 11,
                  color: Colors.grey[600],
                  fontWeight: FontWeight.w500)),
          Text(label,
              style: TextStyle(fontSize: 10,
                  color: Colors.grey[500])),
        ],
      ),
    );
  }

  Widget _ingredientsSection() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('Ingredients',
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
        const SizedBox(height: 12),
        ListView.builder(
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          itemCount: _ingredients.length,
          itemBuilder: (context, index) {
            final ing = _ingredients[index];
            return Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    width: 8,
                    height: 8,
                    margin: const EdgeInsets.only(top: 6, right: 10),
                    decoration: BoxDecoration(
                      color: _ingredientColor(ing.type),
                      shape: BoxShape.circle,
                    ),
                  ),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Text(ing.canonicalName,
                                style: const TextStyle(
                                    fontWeight: FontWeight.w600,
                                    fontSize: 14)),
                            if (ing.insCode != null) ...[
                              const SizedBox(width: 6),
                              Container(
                                padding: const EdgeInsets.symmetric(
                                    horizontal: 6, vertical: 2),
                                decoration: BoxDecoration(
                                  color: Colors.orange[50],
                                  borderRadius: BorderRadius.circular(4),
                                  border: Border.all(
                                      color: Colors.orange[200]!),
                                ),
                                child: Text('INS ${ing.insCode}',
                                    style: TextStyle(
                                        fontSize: 11,
                                        color: Colors.orange[800])),
                              ),
                            ],
                          ),
                          if (ing.function != null)
                            Text(ing.function!,
                                style: TextStyle(fontSize: 12,
                                    color: Colors.grey[600])),
                          if (ing.explanation != null)
                            Text(ing.explanation!,
                                style: TextStyle(fontSize: 12,
                                    color: Colors.grey[700],
                                    height: 1.4)),
                      ],
                    ),
                  ),
                ],
              ),
            );
          },
        ),
      ],
    );
  }

  Widget _nutritionSection() {
    if (_nutrition == null) return const SizedBox.shrink();
    final n = _nutrition!;
    final rows = <Widget>[
      if (n.energyKcal != null)
        _nutritionRow('Energy', '${n.energyKcal!.toStringAsFixed(0)} kcal'),
      if (n.totalFatG != null)
        _nutritionRow('Total Fat', '${n.totalFatG!.toStringAsFixed(1)} g'),
      if (n.saturatedFatG != null)
        _nutritionRow('Saturated Fat', '${n.saturatedFatG!.toStringAsFixed(1)} g'),
      if (n.transFatG != null)
        _nutritionRow('Trans Fat', '${n.transFatG!.toStringAsFixed(1)} g'),
      if (n.totalCarbsG != null)
        _nutritionRow('Total Carbs', '${n.totalCarbsG!.toStringAsFixed(1)} g'),
      if (n.sugarG != null)
        _nutritionRow('Sugar', '${n.sugarG!.toStringAsFixed(1)} g'),
      if (n.dietaryFibreG != null)
        _nutritionRow('Dietary Fibre', '${n.dietaryFibreG!.toStringAsFixed(1)} g'),
      if (n.proteinG != null)
        _nutritionRow('Protein', '${n.proteinG!.toStringAsFixed(1)} g'),
      if (n.sodiumMg != null)
        _nutritionRow('Sodium', '${n.sodiumMg!.toStringAsFixed(0)} mg'),
    ];

    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.grey[200]!),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Nutrition Facts',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
          const SizedBox(height: 16),
          ...rows,
        ],
      ),
    );
  }

  Widget _nutritionRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: TextStyle(fontSize: 13,
              color: AppColors.textSecondary)),
          Text(value, style: const TextStyle(fontSize: 13,
              fontWeight: FontWeight.w600,
              color: AppColors.textPrimary)),
        ],
      ),
    );
  }

  Color _ingredientColor(String? type) {
    switch (type) {
      case 'natural': return AppColors.scoreGood;
      case 'additive': return AppColors.scoreMedium;
      case 'flagged': return AppColors.scorePoor;
      default: return AppColors.textSecondary;
    }
  }
}
