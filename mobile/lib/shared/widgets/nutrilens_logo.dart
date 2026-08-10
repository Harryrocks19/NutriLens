import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';

class NutriLensLogo extends StatelessWidget {
  const NutriLensLogo({super.key, this.size = 72});

  final double size;

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: size,
          height: size,
          decoration: BoxDecoration(
            color: AppColors.primary,
            borderRadius: BorderRadius.circular(size * 0.25),
          ),
          child: Icon(Icons.eco_rounded, color: Colors.white, size: size * 0.55),
        ),
        const SizedBox(height: 12),
        Text(
          'NutriLens',
          style: TextStyle(
            fontSize: size * 0.38,
            fontWeight: FontWeight.w800,
            color: AppColors.primary,
            letterSpacing: -0.5,
          ),
        ),
        Text(
          'See Beyond the Label.',
          style: TextStyle(
            fontSize: size * 0.18,
            color: Colors.grey[600],
            letterSpacing: 0.2,
          ),
        ),
      ],
    );
  }
}
