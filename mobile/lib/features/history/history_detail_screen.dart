import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/providers.dart';
import '../../core/theme/app_theme.dart';

class HistoryDetailScreen extends ConsumerStatefulWidget {
  final String scanId;

  const HistoryDetailScreen({super.key, required this.scanId});

  @override
  ConsumerState<HistoryDetailScreen> createState() => _HistoryDetailScreenState();
}

class _HistoryDetailScreenState extends ConsumerState<HistoryDetailScreen> {
  bool _loading = false;
  Map<String, dynamic>? _scan;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadScan();
  }

  Future<void> _loadScan() async {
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
      final res = await repo.getScan(widget.scanId);
      if (!mounted) return;
      setState(() {
        _scan = res['data'];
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
      appBar: AppBar(title: const Text('Scan Details')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Icon(Icons.error_outline,
                          size: 64, color: AppColors.error),
                      const SizedBox(height: 16),
                      Text(_error!,
                          textAlign: TextAlign.center,
                          style: const TextStyle(color: AppColors.error)),
                    ],
                  ),
                )
              : _scan == null
                  ? const Center(child: Text('Scan not found.'))
                  : SingleChildScrollView(
                      padding: const EdgeInsets.all(20),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.center,
                        children: [
                          const Icon(Icons.receipt_long,
                              size: 64, color: AppColors.primary),
                          const SizedBox(height: 16),
                          Text(
                            _scan?['ocr_product_name'] ?? 'Untitled Product',
                            style: const TextStyle(
                                fontSize: 22, fontWeight: FontWeight.w700),
                          ),
                          const SizedBox(height: 8),
                          Text(
                            _scan?['ocr_brand'] ?? '',
                            style: TextStyle(
                                fontSize: 14,
                                color: AppColors.textSecondary),
                          ),
                          const SizedBox(height: 24),
                          Text(
                            'Scanned on ${_formatDate(_scan?['created_at'])}',
                            style: TextStyle(
                                fontSize: 13,
                                color: AppColors.textSecondary),
                          ),
                          const SizedBox(height: 24),
                          if (_scan?['analysis_result'] != null) ...[
                            _buildAnalysisSection(),
                          ],
                          const SizedBox(height: 24),
                          _buildRawSection(),
                        ],
                      ),
                    ),
      );
  }

  Widget _buildAnalysisSection() {
    final analysis = _scan!['analysis_result'] as Map<String, dynamic>;
    final score = analysis['overall_score'] ?? 0;
    final color = _scoreColor(score);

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
          const Text('Analysis Result',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: Column(
                  children: [
                    Text(score.toInt().toString(),
                        style: const TextStyle(
                            fontSize: 32, fontWeight: FontWeight.w800)),
                    const Text('/100',
                        style: TextStyle(fontSize: 14,
                            color: AppColors.textSecondary)),
                  ],
                ),
              ),
              Container(
                width: 60,
                height: 60,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: color.withAlpha(30),
                ),
                child: Center(
                  child: Text(
                    score.toInt().toString(),
                    style: TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.w700,
                      color: color,
                    ),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceAround,
            children: [
              _scoreChip('Ingredient',
                  analysis['ingredient_score'] ?? 0, color),
              _scoreChip('Nutrition',
                  analysis['nutrition_score'] ?? 0, color),
              _scoreChip('Suitability',
                  analysis['suitability_score'] ?? 0, color),
            ],
          ),
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: color.withAlpha(30),
              borderRadius: BorderRadius.circular(8),
              border: Border.all(color: color.withAlpha(100)),
            ),
            child: Row(
              children: [
                const Icon(Icons.label, size: 18, color: AppColors.primary),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    analysis['action_label'] ?? 'Unknown',
                    style: TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: color,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          if (analysis['methodology_version_id'] != null) ...[
            Row(
              children: [
                const Icon(Icons.info_outline, size: 16,
                    color: AppColors.textSecondary),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Methodology Version: ${analysis['methodology_version_id']}',
                    style: TextStyle(fontSize: 12,
                        color: AppColors.textSecondary),
                  ),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }

  Widget _scoreChip(String label, dynamic score, Color color) {
    final s = (score as num).toDouble();
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: color.withAlpha(20),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: color.withAlpha(100)),
      ),
      child: Column(
        children: [
          Text(
            s.toInt().toString(),
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w700,
              color: color,
            ),
          ),
          const SizedBox(height: 4),
          Text(label,
              style: TextStyle(fontSize: 10,
                  color: AppColors.textSecondary)),
        ],
      ),
    );
  }

  Widget _buildRawSection() {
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
          const Text('Raw OCR Text',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: Colors.grey[100],
              borderRadius: BorderRadius.circular(12),
            ),
            child: Text(
              _scan?['raw_ocr_text'] ?? 'No raw OCR text available.',
              style: const TextStyle(fontSize: 13,
                  fontFamily: 'monospace', height: 1.5),
            ),
          ),
        ],
      ),
    );
  }

  String _formatDate(String? isoString) {
    if (isoString == null || isoString.isEmpty) return 'Unknown date';
    try {
      final date = DateTime.parse(isoString);
      return '${date.day}/${date.month}/${date.year} ${date.hour}:${date.minute.toString().padLeft(2, '0')}';
    } catch (_) {
      return isoString;
    }
  }

  Color _scoreColor(dynamic score) {
    final s = (score as num).toDouble();
    if (s >= 70) return AppColors.scoreGood;
    if (s >= 40) return AppColors.scoreMedium;
    return AppColors.scorePoor;
  }
}
