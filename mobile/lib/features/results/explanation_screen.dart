import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api/providers.dart';
import '../../core/theme/app_theme.dart';
import '../../shared/widgets/explanation_card.dart';

class ExplanationScreen extends ConsumerStatefulWidget {
  final String scanId;

  const ExplanationScreen({super.key, required this.scanId});

  @override
  ConsumerState<ExplanationScreen> createState() => _ExplanationScreenState();
}

class _ExplanationScreenState extends ConsumerState<ExplanationScreen> {
  bool _loading = false;
  String? _explanation;
  bool _isFallback = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadExplanation();
  }

  Future<void> _loadExplanation() async {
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
      final res = await repo.explainProduct(widget.scanId);
      if (!mounted) return;
      setState(() {
        _explanation = res['data']['explanation'] ?? '';
        _isFallback = res['data']['fallback_used'] ?? false;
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
      appBar: AppBar(title: const Text('AI Explanation')),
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
              : _explanation == null
                  ? const Center(child: Text('No explanation available.'))
                  : Padding(
                      padding: const EdgeInsets.all(20),
                      child: ExplanationCard(
                        explanation: _explanation!,
                        isFallback: _isFallback,
                      ),
                    ),
    );
  }
}