import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/providers.dart';
import '../../core/theme/app_theme.dart';

class PersonalSuitabilityScreen extends ConsumerStatefulWidget {
  final String productId;

  const PersonalSuitabilityScreen({super.key, required this.productId});

  @override
  ConsumerState<PersonalSuitabilityScreen> createState() => _PersonalSuitabilityScreenState();
}

class _PersonalSuitabilityScreenState extends ConsumerState<PersonalSuitabilityScreen> {
  bool _loading = false;
  Map<String, dynamic>? _suitability;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadSuitability();
  }

  Future<void> _loadSuitability() async {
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
      final res = await repo.getPersonalSuitability(widget.productId);
      if (!mounted) return;
      setState(() {
        _suitability = res['data'];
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
      appBar: AppBar(title: const Text('Personal Suitability')),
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
                      const SizedBox(height: 16),
                      FilledButton(onPressed: _loadSuitability,
                          child: const Text('Retry')),
                    ],
                  ),
                )
              : _suitability == null
                  ? const Center(child: Text('No suitability data.'))
                  : SingleChildScrollView(
                      padding: const EdgeInsets.all(20),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.center,
                        children: [
                          const Text('Personal Suitability',
                              style: TextStyle(fontSize: 20,
                                  fontWeight: FontWeight.w700)),
                          const SizedBox(height: 16),
                          ScoreGauge(
                            score: (_suitability!['suitability_score'] ?? 0)
                                .toDouble(),
                            size: 200,
                          ),
                          const SizedBox(height: 16),
                          Text('Rules Triggered',
                              style: const TextStyle(fontSize: 18,
                                  fontWeight: FontWeight.w700)),
                          const SizedBox(height: 8),
                          if (_suitability!['reasons'] == null ||
                              (_suitability!['reasons'] as List).isEmpty)
                            Text('No rules triggered - this product matches '
                                'your preferences well.',
                                style: TextStyle(color: AppColors.textSecondary)),
                          if (_suitability!['reasons'] != null &&
                              (_suitability!['reasons'] as List).isNotEmpty)
                            ...(_suitability!['reasons'] as List)
                                .map((r) => _ReasonCard(
                                      code: r['reason_code'] ?? '',
                                      message: r['message'] ?? '',
                                      severity: r['severity'] ?? 'medium',
                                    ))
                                .toList(),
                        ],
                      ),
                    ),
                  ),
    );
  }

  Widget _ReasonCard({
    required String code,
    required String message,
    required String severity,
  }) {
    final color = _severityColor(severity);
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: color.withAlpha(20),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: color.withAlpha(100)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(
              color: color.withAlpha(40),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Icon(Icons.warning, size: 20, color: color),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(code,
                    style: const TextStyle(fontSize: 14,
                        fontWeight: FontWeight.w600,
                        color: AppColors.textPrimary)),
                const SizedBox(height: 4),
                Text(message,
                    style: TextStyle(fontSize: 14,
                        color: AppColors.textSecondary,
                        height: 1.5)),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Color _severityColor(String severity) {
    switch (severity) {
      case 'high': return AppColors.scorePoor;
      case 'medium': return AppColors.scoreMedium;
      case 'low': return AppColors.scoreGood;
      default: return AppColors.textSecondary;
    }
  }
}
