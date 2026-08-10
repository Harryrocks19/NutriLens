import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';

class ScanScreen extends StatelessWidget {
  const ScanScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Scan')),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                width: 120,
                height: 120,
                decoration: BoxDecoration(
                  color: AppColors.primaryContainer,
                  borderRadius: BorderRadius.circular(32),
                ),
                child: const Icon(Icons.qr_code_scanner_rounded,
                    size: 64, color: AppColors.primary),
              ),
              const SizedBox(height: 24),
              const Text('Scanner',
                  style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
              const SizedBox(height: 12),
              Text(
                // DEV PLACEHOLDER — camera + OCR implemented in Phase 3
                '[DEV PLACEHOLDER]\nCamera capture and OCR will be implemented in Phase 3.',
                textAlign: TextAlign.center,
                style: TextStyle(color: Colors.grey[600], height: 1.5),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
