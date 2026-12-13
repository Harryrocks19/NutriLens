import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/providers.dart';
import '../../core/models/ingredient.dart';
import '../../core/theme/app_theme.dart';
import '../../shared/widgets/ingredient_card.dart';

class IngredientAnalysisScreen extends ConsumerStatefulWidget {
  final String scanId;

  const IngredientAnalysisScreen({super.key, required this.scanId});

  @override
  ConsumerState<IngredientAnalysisScreen> createState() => _IngredientAnalysisScreenState();
}

class _IngredientAnalysisScreenState extends ConsumerState<IngredientAnalysisScreen> {
  bool _loading = false;
  List<Ingredient> _ingredients = [];
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadIngredients();
  }

  Future<void> _loadIngredients() async {
    setState(() => _loading = true);
    final repo = ref.read(ocrRepositoryProvider);
    if (repo == null) {
      setState(() {
        _loading = false;
        _error = 'Not authenticated.';
      });
      return;
    }
    try {
      final res = await repo.normalizeScanIngredients(widget.scanId);
      final matches = res['matches'] as List<dynamic>;
      final ingredients = matches.map((m) {
        return NormalizedIngredient.fromJson(m as Map<String, dynamic>);
      }).toList();

      // For matched ingredients, fetch detail from API
      final detailed = <Ingredient>[];
      for (final norm in ingredients) {
        if (norm.matchedIngredientId != null) {
          try {
            final detailRes = await repo.getIngredient(norm.matchedIngredientId!);
            final detail = detailRes['data'] as Map<String, dynamic>;
            detailed.add(Ingredient.fromJson(detail));
          } catch (_) {
            detailed.add(Ingredient(
              id: norm.matchedIngredientId!,
              canonicalName: norm.rawText,
            ));
          }
        } else {
          detailed.add(Ingredient(
            id: '',
            canonicalName: norm.rawText,
          ));
        }
      }

      if (!mounted) return;
      setState(() {
        _ingredients = detailed;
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
      appBar: AppBar(title: const Text('Ingredient Analysis')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Icon(Icons.error_outline, size: 64, color: AppColors.error),
                      const SizedBox(height: 16),
                      Text(_error!,
                          textAlign: TextAlign.center,
                          style: const TextStyle(color: AppColors.error)),
                      const SizedBox(height: 16),
                      FilledButton(onPressed: _loadIngredients, child: const Text('Retry')),
                    ],
                  ),
                )
              : _ingredients.isEmpty
                  ? Center(
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(Icons.restaurant_menu, size: 64, color: Colors.grey[400]),
                          const SizedBox(height: 16),
                          Text('No ingredients found',
                              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                          const SizedBox(height: 8),
                          Text('No ingredients were detected in this product.',
                              style: TextStyle(color: Colors.grey[600])),
                        ],
                      ),
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.all(16),
                      itemCount: _ingredients.length,
                      itemBuilder: (context, index) {
                        final ingredient = _ingredients[index];
                        return Padding(
                          padding: const EdgeInsets.only(bottom: 12),
                          child: IngredientCard(
                            ingredient: ingredient,
                            onTap: () {
                              context.go('/ingredient-detail?id=${ingredient.id}');
                            },
                          ),
                        );
                      },
                    ),
      );
    }
  }
