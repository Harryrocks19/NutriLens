import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/providers.dart';
import '../../core/models/product.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/router.dart';

/// Shown after a successful barcode scan.
/// Reads the product from [barcodeProvider] and fetches nutrition + ingredients.
class ProductDetailScreen extends ConsumerStatefulWidget {
  const ProductDetailScreen({super.key});

  @override
  ConsumerState<ProductDetailScreen> createState() => _ProductDetailScreenState();
}

class _ProductDetailScreenState extends ConsumerState<ProductDetailScreen> {
  ProductNutrition? _nutrition;
  List<ProductIngredient> _ingredients = [];
  bool _loadingDetails = false;
  String? _detailError;

  @override
  void initState() {
    super.initState();
    _loadDetails();
  }

  Future<void> _loadDetails() async {
    final product = ref.read(barcodeProvider).product;
    if (product == null) return;
    setState(() => _loadingDetails = true);
    final repo = ref.read(productRepositoryProvider);
    if (repo == null) {
      setState(() {
        _loadingDetails = false;
        _detailError = 'Not authenticated.';
      });
      return;
    }
    try {
      final results = await Future.wait([
        repo.getNutrition(product.id),
        repo.getIngredients(product.id),
      ]);
      if (!mounted) return;
      setState(() {
        _nutrition = results[0] as ProductNutrition?;
        _ingredients = results[1] as List<ProductIngredient>;
        _loadingDetails = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _loadingDetails = false;
        _detailError = 'Could not load product details.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final barcodeResult = ref.watch(barcodeProvider);
    final product = barcodeResult.product;

    if (product == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Product')),
        body: const Center(child: Text('No product data.')),
      );
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Product'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () {
            ref.read(barcodeProvider.notifier).reset();
            context.go(Routes.scan);
          },
        ),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _ProductHeader(product: product),
            const SizedBox(height: 24),

            // Analysis placeholder — Phases 9–12 will fill this
            _AnalysisPlaceholder(product: product),
            const SizedBox(height: 24),

            if (_loadingDetails)
              const Center(child: CircularProgressIndicator())
            else if (_detailError != null)
              _ErrorCard(message: _detailError!)
            else ...[
              if (_nutrition != null) ...[
                _SectionTitle('Nutrition Facts'),
                const SizedBox(height: 8),
                _NutritionCard(nutrition: _nutrition!),
                const SizedBox(height: 24),
              ],
              if (_ingredients.isNotEmpty) ...[
                _SectionTitle('Ingredients (${_ingredients.length})'),
                const SizedBox(height: 8),
                _IngredientsCard(ingredients: _ingredients),
              ],
            ],
            const SizedBox(height: 32),
          ],
        ),
      ),
    );
  }
}

class _ProductHeader extends StatelessWidget {
  const _ProductHeader({required this.product});
  final Product product;

  @override
  Widget build(BuildContext context) {
    return Row(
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
              if (product.brand != null)
                Text(product.brand!,
                    style: TextStyle(
                        fontSize: 13,
                        color: Colors.grey[600],
                        fontWeight: FontWeight.w500)),
              Text(product.name,
                  style: const TextStyle(
                      fontSize: 20, fontWeight: FontWeight.w700)),
              const SizedBox(height: 4),
              if (product.category != null)
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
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
                    style: TextStyle(fontSize: 12, color: Colors.grey[500])),
              ],
            ],
          ),
        ),
      ],
    );
  }
}

class _AnalysisPlaceholder extends StatelessWidget {
  const _AnalysisPlaceholder({required this.product});
  final Product product;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.grey[100],
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.grey[200]!),
      ),
      child: Column(
        children: [
          const Icon(Icons.analytics_outlined, size: 40, color: AppColors.primary),
          const SizedBox(height: 8),
          const Text('Analysis coming soon',
              style: TextStyle(fontWeight: FontWeight.w600, fontSize: 15)),
          const SizedBox(height: 4),
          Text(
            'Ingredient scoring, nutrition analysis and\npersonal suitability will be added in Phases 9–12.',
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 13, color: Colors.grey[600], height: 1.4),
          ),
        ],
      ),
    );
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle(this.title);
  final String title;

  @override
  Widget build(BuildContext context) {
    return Text(title,
        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700));
  }
}

class _NutritionCard extends StatelessWidget {
  const _NutritionCard({required this.nutrition});
  final ProductNutrition nutrition;

  @override
  Widget build(BuildContext context) {
    final serving = nutrition.servingValue != null
        ? 'Per ${nutrition.servingValue}${nutrition.servingUnit ?? 'g'}'
        : 'Per serving';

    final rows = <(String, String)>[
      if (nutrition.energyKcal != null) ('Energy', '${nutrition.energyKcal!.toStringAsFixed(0)} kcal'),
      if (nutrition.totalFatG != null) ('Total Fat', '${nutrition.totalFatG!.toStringAsFixed(1)} g'),
      if (nutrition.saturatedFatG != null) ('  Saturated Fat', '${nutrition.saturatedFatG!.toStringAsFixed(1)} g'),
      if (nutrition.transFatG != null) ('  Trans Fat', '${nutrition.transFatG!.toStringAsFixed(1)} g'),
      if (nutrition.totalCarbsG != null) ('Total Carbs', '${nutrition.totalCarbsG!.toStringAsFixed(1)} g'),
      if (nutrition.sugarG != null) ('  Sugar', '${nutrition.sugarG!.toStringAsFixed(1)} g'),
      if (nutrition.dietaryFibreG != null) ('Dietary Fibre', '${nutrition.dietaryFibreG!.toStringAsFixed(1)} g'),
      if (nutrition.proteinG != null) ('Protein', '${nutrition.proteinG!.toStringAsFixed(1)} g'),
      if (nutrition.sodiumMg != null) ('Sodium', '${nutrition.sodiumMg!.toStringAsFixed(0)} mg'),
    ];

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(serving,
                style: TextStyle(
                    fontSize: 13,
                    color: Colors.grey[600],
                    fontWeight: FontWeight.w500)),
            const Divider(height: 16),
            ...rows.map((r) => Padding(
                  padding: const EdgeInsets.symmetric(vertical: 3),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(r.$1, style: const TextStyle(fontSize: 14)),
                      Text(r.$2,
                          style: const TextStyle(
                              fontSize: 14, fontWeight: FontWeight.w600)),
                    ],
                  ),
                )),
          ],
        ),
      ),
    );
  }
}

class _IngredientsCard extends StatelessWidget {
  const _IngredientsCard({required this.ingredients});
  final List<ProductIngredient> ingredients;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: ingredients.map((ing) => _IngredientRow(ingredient: ing)).toList(),
        ),
      ),
    );
  }
}

class _IngredientRow extends StatelessWidget {
  const _IngredientRow({required this.ingredient});
  final ProductIngredient ingredient;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 8,
            height: 8,
            margin: const EdgeInsets.only(top: 5, right: 10),
            decoration: const BoxDecoration(
              color: AppColors.primary,
              shape: BoxShape.circle,
            ),
          ),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text(ingredient.canonicalName,
                        style: const TextStyle(
                            fontWeight: FontWeight.w600, fontSize: 14)),
                    if (ingredient.insCode != null) ...[
                      const SizedBox(width: 6),
                      Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 6, vertical: 2),
                        decoration: BoxDecoration(
                          color: Colors.orange[50],
                          borderRadius: BorderRadius.circular(4),
                          border: Border.all(color: Colors.orange[200]!),
                        ),
                        child: Text('INS ${ingredient.insCode}',
                            style: TextStyle(
                                fontSize: 11, color: Colors.orange[800])),
                      ),
                    ],
                  ],
                ),
                if (ingredient.function != null)
                  Text(ingredient.function!,
                      style: TextStyle(fontSize: 12, color: Colors.grey[600])),
                if (ingredient.explanation != null)
                  Text(ingredient.explanation!,
                      style: TextStyle(
                          fontSize: 12,
                          color: Colors.grey[700],
                          height: 1.4)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _ErrorCard extends StatelessWidget {
  const _ErrorCard({required this.message});
  final String message;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.error.withAlpha(15),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.error.withAlpha(60)),
      ),
      child: Row(
        children: [
          const Icon(Icons.error_outline, color: AppColors.error),
          const SizedBox(width: 12),
          Expanded(
              child: Text(message,
                  style: const TextStyle(color: AppColors.error))),
        ],
      ),
    );
  }
}
