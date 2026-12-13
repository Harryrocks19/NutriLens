import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';

class ActionLabel extends StatelessWidget {
  const ActionLabel({super.key, required this.label});

  final String label;

  @override
  Widget build(BuildContext context) {
    final color = _labelColor(label);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      decoration: BoxDecoration(
        color: color.withAlpha(30),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: color.withAlpha(150)),
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: 14,
          fontWeight: FontWeight.w700,
          color: color,
        ),
      ),
    );
  }

  Color _labelColor(String label) {
    switch (label) {
      case 'Better Choice': return AppColors.scoreGood;
      case 'Occasional Choice': return AppColors.scoreMedium;
      case 'Not a Good Match': return AppColors.scorePoor;
      default: return Colors.grey;
    }
  }
}