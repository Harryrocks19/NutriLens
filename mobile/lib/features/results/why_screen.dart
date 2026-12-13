import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';

class WhyScreen extends StatelessWidget {
  const WhyScreen({super.key, required this.reasons});

  final List<Map<String, dynamic>> reasons;

  @override
  Widget build(BuildContext context) {
    final topReasons = reasons.take(4).toList();
    return Scaffold(
      appBar: AppBar(title: const Text('Why This Score?')),
      body: topReasons.isEmpty
          ? const Center(
              child: Text('No specific reasons found.'),
            )
          : ListView.builder(
              padding: const EdgeInsets.all(16),
              itemCount: topReasons.length,
              itemBuilder: (context, index) {
                final reason = topReasons[index];
                return _reasonCard(index + 1, reason);
              },
            ),
    );
  }

  Widget _reasonCard(int rank, Map<String, dynamic> reason) {
    final weight = reason['weight'] ?? 0;
    final color = _weightColor(weight);
    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.textSecondary.withAlpha(60)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(6),
                decoration: BoxDecoration(
                  color: color.withAlpha(30),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  '#$rank',
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                    color: color,
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  reason['reason_code'] ?? 'Unknown',
                  style: const TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    color: AppColors.textPrimary,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            reason['explanation'] ?? 'No explanation available.',
            style: const TextStyle(
              fontSize: 14,
              color: AppColors.textSecondary,
              height: 1.5,
            ),
          ),
        ],
      ),
    );
  }

  Color _weightColor(double weight) {
    if (weight >= 20) return AppColors.scorePoor;
    if (weight >= 10) return AppColors.scoreMedium;
    return AppColors.scoreGood;
  }
}