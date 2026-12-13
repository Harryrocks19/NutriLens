import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/providers.dart';
import '../../core/theme/app_theme.dart';
import '../../shared/widgets/action_label.dart';
import '../../shared/widgets/score_gauge.dart';
import '../../shared/widgets/three_layer_result.dart';

class ResultScreen extends ConsumerStatefulWidget {
  final String scanId;

  const ResultScreen({super.key, required this.scanId});

  @override
  ConsumerState<ResultScreen> createState() => _ResultScreenState();
}

class _ResultScreenState extends ConsumerState<ResultScreen> {
  bool _loading = false;
  Map<String, dynamic>? _analysis;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadAnalysis();
  }

  Future<void> _loadAnalysis() async {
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
      final res = await repo.getAnalysis(widget.scanId);
      if (!mounted) return;
      setState(() {
        _analysis = res['data'];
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
      appBar: AppBar(title: const Text('Analysis Result')),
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
                      FilledButton(onPressed: _loadAnalysis, child: const Text('Retry')),
                    ],
                  ),
                )
              : _analysis == null
                  ? const Center(child: Text('No analysis available.'))
                  : SingleChildScrollView(
                      padding: const EdgeInsets.all(20),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.center,
                        children: [
                          ScoreGauge(
                            score: (_analysis!['overall_score'] ?? 0).toDouble(),
                            size: 200,
                          ),
                          const SizedBox(height: 24),
                          ActionLabel(
                            label: _analysis!['action_label'] ?? 'Unknown',
                          ),
                          const SizedBox(height: 24),
                          ThreeLayerResult(
                            scores: {
                              'ingredient_score':
                                  (_analysis!['ingredient_score'] ?? 0).toDouble(),
                              'nutrition_score':
                                  (_analysis!['nutrition_score'] ?? 0).toDouble(),
                              'suitability_score':
                                  (_analysis!['suitability_score'] ?? 0).toDouble(),
                            },
                          ),
                          const SizedBox(height: 24),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              onPressed: () {
                                context.go(
                                  '/why?reasons=${_encodeReasons(_analysis!['reasons'] ?? [])}',
                                );
                              },
                              icon: const Icon(Icons.help_outline),
                              label: const Text('Why this score?'),
                            ),
                          ),
                          const SizedBox(height: 24),
                          _infoRow('Methodology Version',
                              _analysis!['methodology_version'] ?? 'N/A'),
                          const SizedBox(height: 8),
                          _infoRow('Confidence',
                              '${((_analysis!['confidence'] ?? 0) * 100).toInt()}%'),
                        ],
                      ),
                    ),
    );
  }

  Widget _infoRow(String label, String value) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Text(
          '$label: ',
          style: const TextStyle(
            fontSize: 12,
            color: AppColors.textSecondary,
          ),
        ),
        Text(
          value,
          style: const TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w600,
            color: AppColors.textPrimary,
          ),
        ),
      ],
    );
  }

  String _encodeReasons(List<dynamic> reasons) {
    return reasons
        .map((r) => '${r['reason_code']}:${r['explanation']}')
        .join('|||');
  }
}