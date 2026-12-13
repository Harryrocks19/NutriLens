import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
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
  CameraController? _cameraController;
  bool _torchOn = false;
  bool _processing = false;

  @override
  void dispose() {
    _controller.dispose();
    _cameraController?.dispose();
    super.dispose();
  }

  @override
  void initState() {
    super.initState();
    _initCameras();
  }

  Future<void> _initCameras() async {
    try {
      final cameras = await availableCameras();
      if (!mounted) return;
      setState(() {});
      if (cameras.isNotEmpty) {
        _cameraController = CameraController(
          cameras[0],
          ResolutionPreset.medium,
          enableAudio: false,
        );
        await _cameraController!.initialize();
        if (!mounted) return;
        setState(() {});
      }
    } catch (e) {
      // Camera not available on this device/emulator
      debugPrint('Camera init failed: $e');
    }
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
                _startOcrFlow();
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

  Future<void> _startOcrFlow() async {
    setState(() => _processing = true);
    await _controller.stop();

    if (!mounted) return;

    // Show source selection: camera or gallery
    final source = await showModalBottomSheet<ImageSource?>(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (_) => Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.camera_alt_outlined, size: 48, color: AppColors.primary),
            const SizedBox(height: 16),
            const Text('Capture Label Image',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
            const SizedBox(height: 24),
            ListTile(
              leading: const Icon(Icons.camera_alt),
              title: const Text('Take Photo'),
              onTap: () => Navigator.pop(context, ImageSource.camera),
            ),
            ListTile(
              leading: const Icon(Icons.photo_library),
              title: const Text('Choose from Gallery'),
              onTap: () => Navigator.pop(context, ImageSource.gallery),
            ),
            const SizedBox(height: 8),
          ],
        ),
      ),
    );

    if (!mounted) {
      setState(() => _processing = false);
      await _controller.start();
      return;
    }

    if (source == null) {
      setState(() => _processing = false);
      await _controller.start();
      return;
    }

    XFile? imageFile;
    if (source == ImageSource.camera) {
      if (_cameraController == null || !_cameraController!.value.isInitialized) {
        setState(() => _processing = false);
        await _controller.start();
        _showErrorSnack('Camera not available.');
        return;
      }
      try {
        final photo = await _cameraController!.takePicture();
        imageFile = XFile(photo.path);
      } catch (e) {
        setState(() => _processing = false);
        await _controller.start();
        _showErrorSnack('Failed to capture photo.');
        return;
      }
    } else {
      imageFile = await ImagePicker().pickImage(source: ImageSource.gallery);
    }

    if (!mounted) {
      setState(() => _processing = false);
      await _controller.start();
      return;
    }

    if (imageFile == null) {
      setState(() => _processing = false);
      await _controller.start();
      return;
    }

    // Read image bytes
    final bytes = await imageFile.readAsBytes();

    // Create scan session
    final repo = ref.read(ocrRepositoryProvider);
    if (repo == null) {
      setState(() => _processing = false);
      await _controller.start();
      _showErrorSnack('Not authenticated.');
      return;
    }

    try {
      final createRes = await ref.read(authedClientProvider)!.post(
        '/api/v1/scans',
        {'input_type': 'image'},
      );
      final scanId = createRes['data']['id'] as String;

      // Upload image
      await repo.uploadImage(scanId, bytes, imageFile.name);

      // Navigate to OCR review (triggerOCR happens there)
      if (!mounted) return;
      context.go('/ocr-review?scanId=$scanId');
    } catch (e) {
      setState(() => _processing = false);
      await _controller.start();
      _showErrorSnack('Scan failed: $e');
    }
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
