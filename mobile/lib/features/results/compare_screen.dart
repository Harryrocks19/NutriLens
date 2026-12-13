import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/providers.dart';
import '../../core/theme/app_theme.dart';
import '../../shared/widgets/action_label.dart';
import '../../shared/widgets/score_gauge.dart';

class CompareScreen extends ConsumerStatefulWidget {
  final String productAId;
  final String productBId;

  const CompareScreen({super.key, required this.productAId, required this.productBId});

  @override
  ConsumerState<CompareScreen> createState() => _CompareScreenState();
}

class _CompareScreenState extends ConsumerState<CompareScreen> {
  bool _loading = false;
  Map<String, dynamic>? _comparison;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadComparison();
  }

  Future<void> _loadComparison() async {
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
      final res = await repo.compareProducts(widget.productAId, widget.productBId);
      if (!mounted) return;
      setState(() {
        _comparison = res['data'];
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
      appBar: AppBar(title: const Text('Product Comparison')),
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
                    ],
                  ),
                )
              : _comparison == null
                  ? const Center(child: Text('No comparison data.'))
                  : Column(
                      children: [
                        Padding(
                          padding: const EdgeInsets.all(16),
                          child: Row(
                            children: [
                              Expanded(
                                child: _productColumn(
                                  'A',
                                  _comparison!['product_a'],
                                  _comparison!['winner'] == 'a',
                                ),
                              ),
                              Expanded(
                                child: _productColumn(
                                  'B',
                                  _comparison!['product_b'],
                                  _comparison!['winner'] == 'b',
                                ),
                              ),
                            ],
                          ),
                        ),
                        if (_comparison!['nutrition_diff']?['available'] == true) ...[
                          Padding(
                            padding: const EdgeInsets.all(16),
                            child: _nutritionDiffSection(
                              _comparison!['nutrition_diff']!['diffs'],
                            ),
                          ),
                        ],
                      ],
                    ),
    );
  }

  Widget _productColumn(String label, Map<String, dynamic>? product, bool isWinner) {
    if (product == null) return const SizedBox.shrink();
    final score = (product['overall_score'] ?? 0).toDouble();
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(
          color: isWinner ? AppColors.scoreGood : Colors.grey[300]!,
          width: isWinner ? 2 : 1,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Text(
                'Product $label',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: isWinner ? AppColors.scoreGood : AppColors.textSecondary,
                ),
              ),
              const Spacer(),
              if (isWinner)
                const Icon(Icons.emoji_events, color: Colors.amber, size: 20),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            product['name'] ?? 'Unknown',
            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 4),
          Text(
            product['brand'] ?? '',
            style: TextStyle(fontSize: 13, color: AppColors.textSecondary),
          ),
          const SizedBox(height: 12),
          ScoreGauge(score: score, size: 100),
          const SizedBox(height: 8),
          ActionLabel(label: product['action_label'] ?? 'Unknown'),
          const SizedBox(height: 8),
          if (product['nutrition'] != null) ...[
            _nutritionRow('Energy', '${product['nutrition']['energy_kcal'] ?? '-'} kcal'),
            _nutritionRow('Sugar', '${product['nutrition']['sugar_g'] ?? '-'} g'),
            _nutritionRow('Sodium', '${product['nutrition']['sodium_mg'] ?? '-'} mg'),
            _nutritionRow('Protein', '${product['nutrition']['protein_g'] ?? '-'} g'),
          ],
        ],
      ),
    );
  }

  Widget _nutritionRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: TextStyle(fontSize: 12, color: AppColors.textSecondary)),
          Text(value, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
        ],
      ),
    );
  }

  Widget _nutritionDiffSection(Map<String, dynamic> diffs) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: Colors.grey[300]!),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Key Differences',
            style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 12),
          ...diffs.entries.map((entry) {
            final diff = entry.value as Map<String, dynamic>;
            final better = diff['better'];
            return Padding(
              padding: const EdgeInsets.symmetric(vertical: 4),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      diff['label'],
                      style: const TextStyle(fontSize: 13),
                    ),
                  ),
                  Text(
                    '${diff['product_a']}',
                    style: TextStyle(fontSize: 13, color: better == 'a' ? AppColors.scoreGood : better == 'b' ? AppColors.scoreMedium : AppColors.textSecondary),
                  ),
                  const Text(' vs ', style: TextStyle(fontSize: 13)),
                  Text(
                    '${diff['product_b']}',
                    style: TextStyle(fontSize: 13, color: better == 'a' ? AppColors.scoreGood : better == 'b' ? AppColors.scoreMedium : AppColors.textSecondary),
                  ),
                  const SizedBox(width: 8),
                  Text(
                    better == 'tie' ? '=' : (better == 'a' ? '<' : '>'),
                    style: TextStyle(fontSize: 13, color: better == 'a' ? AppColors.scoreGood : better == 'b' ? AppColors.scoreMedium : AppColors.textSecondary),
                  ),
                ],
              ),
            );
          }),
        ],
      ),
    );
  }
}