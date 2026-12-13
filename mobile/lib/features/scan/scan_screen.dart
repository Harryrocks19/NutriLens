import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../../core/api/providers.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/router.dart';

class ScanScreen extends ConsumerStatefulWidget {
  const ScanScreen({super.key});

  @override
  ConsumerState<ScanScreen> createState() => _ScanScreenState();
}

class _ScanScreenState extends ConsumerState<ScanScreen> {
  final MobileScannerController _controller = MobileScannerController(
    detectionSpeed: DetectionSpeed.noDuplicates,
  );
  bool _torchOn = false;
  bool _processing = false;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _onDetect(BarcodeCapture capture) async {
    if (_processing) return;
    final barcode = capture.barcodes.firstOrNull?.rawValue;
    if (barcode == null || barcode.isEmpty) return;

    setState(() => _processing = true);
    await _controller.stop();

    await ref.read(barcodeProvider.notifier).lookup(barcode);

    if (!mounted) return;
    final result = ref.read(barcodeProvider);

    if (result.state == BarcodeState.found) {
      context.go(Routes.productDetail);
    } else if (result.state == BarcodeState.notFound) {
      _showNotFoundSheet(barcode);
    } else {
      _showErrorSnack(result.errorMessage ?? 'Lookup failed.');
      setState(() => _processing = false);
      await _controller.start();
    }
  }

  void _showNotFoundSheet(String barcode) {
    showModalBottomSheet<void>(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (_) => Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.search_off_rounded, size: 48, color: AppColors.primary),
            const SizedBox(height: 16),
            const Text('Product not found',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
            const SizedBox(height: 8),
            Text(
              'Barcode $barcode is not in our database yet.\nYou can scan the label text instead.',
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.grey[600], height: 1.5),
            ),
            const SizedBox(height: 24),
            FilledButton.icon(
              onPressed: () {
                Navigator.pop(context);
                // OCR fallback — Phase 8
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(content: Text('Label OCR coming in Phase 8.')),
                );
                setState(() => _processing = false);
                _controller.start();
              },
              icon: const Icon(Icons.document_scanner_outlined),
              label: const Text('Scan Label Instead'),
            ),
            const SizedBox(height: 12),
            OutlinedButton(
              onPressed: () {
                Navigator.pop(context);
                setState(() => _processing = false);
                _controller.start();
              },
              child: const Text('Try Again'),
            ),
            const SizedBox(height: 8),
          ],
        ),
      ),
    );
  }

  void _showErrorSnack(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        backgroundColor: AppColors.error,
        behavior: SnackBarBehavior.floating,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final barcodeState = ref.watch(barcodeProvider);
    final isLoading = barcodeState.state == BarcodeState.loading || _processing;

    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        backgroundColor: Colors.black,
        foregroundColor: Colors.white,
        title: const Text('Scan Barcode'),
        actions: [
          IconButton(
            icon: Icon(_torchOn ? Icons.flash_on : Icons.flash_off),
            color: _torchOn ? Colors.yellow : Colors.white,
            onPressed: () {
              _controller.toggleTorch();
              setState(() => _torchOn = !_torchOn);
            },
          ),
        ],
      ),
      body: Stack(
        children: [
          // Camera preview
          MobileScanner(
            controller: _controller,
            onDetect: _onDetect,
          ),

          // Scan frame overlay
          _ScanOverlay(isLoading: isLoading),

          // Bottom hint
          Positioned(
            bottom: 40,
            left: 0,
            right: 0,
            child: Column(
              children: [
                if (isLoading)
                  const CircularProgressIndicator(color: Colors.white)
                else
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 10),
                    decoration: BoxDecoration(
                      color: Colors.black54,
                      borderRadius: BorderRadius.circular(24),
                    ),
                    child: const Text(
                      'Point at a barcode to scan',
                      style: TextStyle(color: Colors.white, fontSize: 14),
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _ScanOverlay extends StatelessWidget {
  const _ScanOverlay({required this.isLoading});
  final bool isLoading;

  @override
  Widget build(BuildContext context) {
    return CustomPaint(
      painter: _OverlayPainter(isLoading: isLoading),
      child: const SizedBox.expand(),
    );
  }
}

class _OverlayPainter extends CustomPainter {
  const _OverlayPainter({required this.isLoading});
  final bool isLoading;

  @override
  void paint(Canvas canvas, Size size) {
    const frameW = 260.0;
    const frameH = 160.0;
    final cx = size.width / 2;
    final cy = size.height / 2 - 40;
    final rect = Rect.fromCenter(
      center: Offset(cx, cy),
      width: frameW,
      height: frameH,
    );

    // Dim everything outside the frame
    final dimPaint = Paint()..color = Colors.black54;
    canvas.drawPath(
      Path.combine(
        PathOperation.difference,
        Path()..addRect(Rect.fromLTWH(0, 0, size.width, size.height)),
        Path()..addRRect(RRect.fromRectAndRadius(rect, const Radius.circular(12))),
      ),
      dimPaint,
    );

    // Frame border
    final borderPaint = Paint()
      ..color = isLoading ? Colors.orange : AppColors.primary
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3;
    canvas.drawRRect(
      RRect.fromRectAndRadius(rect, const Radius.circular(12)),
      borderPaint,
    );

    // Corner accents
    const cornerLen = 24.0;
    final cornerPaint = Paint()
      ..color = Colors.white
      ..style = PaintingStyle.stroke
      ..strokeWidth = 4
      ..strokeCap = StrokeCap.round;

    final corners = [
      [rect.topLeft, Offset(rect.left + cornerLen, rect.top), Offset(rect.left, rect.top + cornerLen)],
      [rect.topRight, Offset(rect.right - cornerLen, rect.top), Offset(rect.right, rect.top + cornerLen)],
      [rect.bottomLeft, Offset(rect.left + cornerLen, rect.bottom), Offset(rect.left, rect.bottom - cornerLen)],
      [rect.bottomRight, Offset(rect.right - cornerLen, rect.bottom), Offset(rect.right, rect.bottom - cornerLen)],
    ];
    for (final c in corners) {
      canvas.drawLine(c[1], c[0], cornerPaint);
      canvas.drawLine(c[0], c[2], cornerPaint);
    }
  }

  @override
  bool shouldRepaint(_OverlayPainter old) => old.isLoading != isLoading;
}
