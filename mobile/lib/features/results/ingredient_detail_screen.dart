import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/providers.dart';
import '../../core/models/ingredient.dart';
import '../../core/theme/app_theme.dart';

class IngredientDetailScreen extends ConsumerStatefulWidget {
  final String ingredientId;

  const IngredientDetailScreen({super.key, required this.ingredientId});

  @override
  ConsumerState<IngredientDetailScreen> createState() => _IngredientDetailScreenState();
}

class _IngredientDetailScreenState extends ConsumerState<IngredientDetailScreen> {
  bool _loading = false;
  Ingredient? _ingredient;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadIngredient();
  }

  Future<void> _loadIngredient() async {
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
      final res = await repo.getIngredient(widget.ingredientId);
      final data = res['data'] as Map<String, dynamic>;
      if (!mounted) return;
      setState(() {
        _ingredient = Ingredient.fromJson(data);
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

  Color _ingredientColor(String? type) {
    switch (type) {
      case 'natural': return AppColors.scoreGood;
      case 'additive': return AppColors.scoreMedium;
      case 'flagged': return AppColors.scorePoor;
      default: return Colors.grey;
    }
  }
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Ingredient Details')),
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
              : _ingredient == null
                  ? const Center(child: Text('Ingredient not found.'))
                  : SingleChildScrollView(
                      padding: const EdgeInsets.all(24),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          _buildHeader(),
                          const SizedBox(height: 24),
                          if (_ingredient!.aliases.isNotEmpty) ...[
                            _buildAliasesSection(),
                            const SizedBox(height: 24),
                          ],
                          if (_ingredient!.evidence.isNotEmpty) ...[
                            _buildEvidenceSection(),
                          ],
                        ],
                      ),
                    ),
    );
  }

  Widget _buildHeader() {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: Colors.grey[200]!),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  _ingredient!.canonicalName,
                  style: const TextStyle(
                    fontSize: 26,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                decoration: BoxDecoration(
                  color: _ingredientColor(_ingredient!.type).withAlpha(30),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(
                      color: _ingredientColor(_ingredient!.type)
                          .withAlpha(100)),
                ),
                child: Text(
                  _ingredient!.type?.toUpperCase() ?? 'UNKNOWN',
                  style: TextStyle(
                    fontSize: 12,
                    color: _ingredientColor(_ingredient!.type),
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (_ingredient!.insCode != null) ...[
            Text('INS ${_ingredient!.insCode}',
                style: const TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    color: AppColors.primary)),
            const SizedBox(height: 4),
          ],
          if (_ingredient!.function != null) ...[
            Text(
              'Function: ${_ingredient!.function}',
              style: const TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w500),
            ),
            const SizedBox(height: 4),
          ],
          const SizedBox(height: 8),
          const Divider(),
          const SizedBox(height: 8),
          const Text('Explanation',
              style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          Text(
            _ingredient!.explanation ?? 'No explanation available.',
            style: TextStyle(
                fontSize: 15,
                height: 1.6,
                color: Colors.grey[800]),
          ),
        ],
      ),
    );
  }

  Widget _buildAliasesSection() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('Aliases',
            style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: _ingredient!.aliases.map((a) => Chip(
            label: Text(a.alias),
            backgroundColor: AppColors.tertiaryContainer,
          )).toList(),
        ),
      ],
    );
  }

  Widget _buildEvidenceSection() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('Evidence',
            style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        ..._ingredient!.evidence.map((e) => Container(
          margin: const EdgeInsets.only(bottom: 12),
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: AppColors.surface,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: Colors.grey[200]!),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (e.claimType != null) ...[
                Text(e.claimType!,
                    style: const TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                        color: AppColors.primary)),
                const SizedBox(height: 4),
              ],
              Text(
                e.notes ?? 'No notes available.',
                style: const TextStyle(fontSize: 14),
              ),
              if (e.source != null) ...[
                const SizedBox(height: 8),
                Text(
                  'Source: ${e.source!.title}',
                  style: TextStyle(
                      fontSize: 12,
                      color: Colors.grey[600],
                      fontStyle: FontStyle.italic),
                ),
                if (e.source!.evidenceLevel != null)
                  Text(
                    'Evidence Level: ${e.source!.evidenceLevel}',
                    style: TextStyle(
                        fontSize: 12,
                        color: Colors.grey[600],
                        fontStyle: FontStyle.italic),
                  ),
              ],
            ],
          ),
        )),
      ],
    );
  }
}