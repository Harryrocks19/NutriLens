import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/providers.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/router.dart';

class OcrReviewScreen extends ConsumerStatefulWidget {
  final String scanId;

  const OcrReviewScreen({super.key, required this.scanId});

  @override
  ConsumerState<OcrReviewScreen> createState() => _OcrReviewScreenState();
}

class _OcrReviewScreenState extends ConsumerState<OcrReviewScreen> {
  bool _loading = false;
  Map<String, dynamic>? _ocrData;
  String? _error;

  final _productNameCtrl = TextEditingController();
  final _brandCtrl = TextEditingController();
  final _ingredientsCtrl = TextEditingController();

  @override
  void initState() {
    super.initState();
    _loadOcrData();
  }

  @override
  void dispose() {
    _productNameCtrl.dispose();
    _brandCtrl.dispose();
    _ingredientsCtrl.dispose();
    super.dispose();
  }

  Future<void> _loadOcrData() async {
    final repo = ref.read(ocrRepositoryProvider);
    if (repo == null) {
      setState(() => _error = 'Not authenticated.');
      return;
    }
    try {
      final res = await repo.triggerOcr(widget.scanId);
      final data = res['data'] as Map<String, dynamic>;
      setState(() {
        _ocrData = data;
        _productNameCtrl.text = data['ocr_product_name'] ?? '';
        _brandCtrl.text = data['ocr_brand'] ?? '';
        _ingredientsCtrl.text = data['raw_ocr_text'] ?? '';
      });
    } catch (e) {
      setState(() => _error = e.toString());
    }
  }

  Color _confidenceColor(double? confidence) {
    if (confidence == null) return Colors.grey;
    if (confidence > 0.8) return AppColors.scoreGood;
    if (confidence > 0.5) return AppColors.scoreMedium;
    return AppColors.scorePoor;
  }

  Future<void> _confirmFields() async {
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
      await repo.confirmExtractedFields(widget.scanId, {
        'product_name': _productNameCtrl.text.trim(),
        'brand': _brandCtrl.text.trim(),
        'ingredients_raw': _ingredientsCtrl.text.trim(),
        'nutrition_raw': _ocrData?['ocr_nutrition_raw'],
      });
      if (!mounted) return;
      context.go(Routes.productDetail);
    } catch (e) {
      setState(() {
        _loading = false;
        _error = e.toString();
      });
    }
  }
  @override
  Widget build(BuildContext context) {
    if (_error != null) {
      return Scaffold(
        appBar: AppBar(title: const Text('OCR Review')),
        body: Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.error_outline, size: 64, color: AppColors.error),
              const SizedBox(height: 16),
              Text('OCR failed', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
              const SizedBox(height: 8),
              Text(_error!, textAlign: TextAlign.center),
              const SizedBox(height: 16),
              FilledButton(onPressed: _loadOcrData, child: const Text('Retry')),
            ],
          ),
        ),
      );
    }

    if (_ocrData == null) {
      return const Scaffold(
        body: Center(child: CircularProgressIndicator()),
      );
    }

    final confidence = (_ocrData?['ocr_confidence'] as num?)?.toDouble() ?? 0.0;

    return Scaffold(
      appBar: AppBar(title: const Text('Review Extracted Fields')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Review the extracted information before analysis.',
              style: TextStyle(color: Colors.grey[600]),
            ),
            const SizedBox(height: 24),

            Row(
              children: [
                const Icon(Icons.info_outline, size: 18, color: AppColors.primary),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'OCR Confidence: ${(confidence * 100).toStringAsFixed(0)}%',
                    style: TextStyle(
                      color: _confidenceColor(confidence),
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            LinearProgressIndicator(
              value: confidence.clamp(0.0, 1.0),
              backgroundColor: Colors.grey[300],
              color: _confidenceColor(confidence),
            ),
            const SizedBox(height: 24),

            TextField(
              controller: _productNameCtrl,
              decoration: const InputDecoration(
                labelText: 'Product Name',
                prefixIcon: Icon(Icons.label_outlined),
              ),
            ),
            const SizedBox(height: 16),

            TextField(
              controller: _brandCtrl,
              decoration: const InputDecoration(
                labelText: 'Brand',
                prefixIcon: Icon(Icons.branding_watermark_outlined),
              ),
            ),
            const SizedBox(height: 24),

            const Text('Ingredients', style: TextStyle(fontWeight: FontWeight.w600)),
            const SizedBox(height: 8),
            TextField(
              controller: _ingredientsCtrl,
              maxLines: 6,
              decoration: const InputDecoration(
                labelText: 'Ingredients (comma-separated)',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 24),

            ExpansionTile(
              title: const Text('Raw OCR Text'),
              children: [
                Padding(
                  padding: const EdgeInsets.all(16),
                  child: Text(
                    _ocrData?['raw_ocr_text'] ?? '',
                    style: const TextStyle(fontSize: 12, fontFamily: 'monospace'),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 32),

            FilledButton(
              onPressed: _loading ? null : _confirmFields,
              child: _loading
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                    )
                  : const Text('Confirm & Analyze'),
            ),
          ],
        ),
      ),
    );
  }
}