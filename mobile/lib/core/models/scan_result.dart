class ScanResult {
  const ScanResult({
    required this.id,
    required this.productName,
    required this.scannedAt,
    this.overallScore,
    this.recommendation = '',
  });

  final String id;
  final String productName;
  final DateTime scannedAt;
  final int? overallScore;
  final String recommendation;
}
