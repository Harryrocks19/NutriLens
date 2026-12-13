import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/providers.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/router.dart';

class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  bool _loading = false;
  List<Map<String, dynamic>> _recentScans = [];
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadRecentScans();
  }

  Future<void> _loadRecentScans() async {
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
      final res = await repo.getScans(limit: 5);
      if (!mounted) return;
      setState(() {
        _recentScans = List<Map<String, dynamic>>.from(res['data']['scans'] ?? []);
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
    final profile = ref.watch(userProfileProvider);
    final greeting = profile.name.isNotEmpty ? 'Hi, ${profile.name}!' : 'Welcome!';

    return Scaffold(
      appBar: AppBar(
        title: const Text('NutriLens'),
        actions: [
          IconButton(
            icon: const Icon(Icons.person_outline),
            onPressed: () => context.go(Routes.profile),
          ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(greeting,
                style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
            const SizedBox(height: 4),
            Text('Scan a product to get started.',
                style: TextStyle(color: Colors.grey[600])),
            const SizedBox(height: 28),
            _ScanCta(onTap: () => context.go(Routes.scan)),
            const SizedBox(height: 16),
            _QuickActionRow(),
            const SizedBox(height: 28),
            _ProfileSummaryCard(isComplete: profile.isComplete),
            const SizedBox(height: 28),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('Recent Scans',
                    style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600)),
                TextButton(
                  onPressed: () => context.go(Routes.history),
                  child: const Text('See all'),
                ),
              ],
            ),
            const SizedBox(height: 8),
            _error != null
                ? _ErrorMessage(message: _error!)
                : _loading
                    ? const _RecentScansLoading()
                    : _recentScans.isEmpty
                        ? const _RecentScansEmpty()
                        : _RecentScansList(scans: _recentScans),
          ],
        ),
      ),
    );
  }
}

class _ScanCta extends StatelessWidget {
  const _ScanCta({required this.onTap});
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(vertical: 32),
        decoration: BoxDecoration(
          gradient: const LinearGradient(
            colors: [AppColors.primary, AppColors.secondary],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
          borderRadius: BorderRadius.circular(20),
          boxShadow: [
            BoxShadow(
              color: AppColors.primary.withAlpha(80),
              blurRadius: 16,
              offset: const Offset(0, 6),
            ),
          ],
        ),
        child: const Column(
          children: [
            Icon(Icons.qr_code_scanner_rounded, size: 56, color: Colors.white),
            SizedBox(height: 12),
            Text('Scan a Product',
                style: TextStyle(
                    fontSize: 20, fontWeight: FontWeight.w700, color: Colors.white)),
            SizedBox(height: 4),
            Text('Barcode or food label',
                style: TextStyle(fontSize: 14, color: Colors.white70)),
          ],
        ),
      ),
    );
  }
}

class _ProfileSummaryCard extends StatelessWidget {
  const _ProfileSummaryCard({required this.isComplete});
  final bool isComplete;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: AppColors.primaryContainer,
                borderRadius: BorderRadius.circular(12),
              ),
              child: const Icon(Icons.person_rounded, color: AppColors.primary),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Your Profile',
                      style: TextStyle(fontWeight: FontWeight.w600)),
                  Text(
                    isComplete
                        ? 'Profile set up'
                        : 'Complete your profile for personalised results',
                    style: TextStyle(fontSize: 13, color: Colors.grey[600]),
                  ),
                ],
              ),
            ),
            const Icon(Icons.chevron_right, color: Colors.grey),
          ],
        ),
      ),
    );
  }
}

class _RecentScansList extends StatelessWidget {
  const _RecentScansList({required this.scans});
  final List<Map<String, dynamic>> scans;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: scans.map((scan) => _RecentScanItem(scan: scan)).toList(),
    );
  }
}

class _RecentScanItem extends StatelessWidget {
  const _RecentScanItem({required this.scan});
  final Map<String, dynamic> scan;

  @override
  Widget build(BuildContext context) {
    final analysis = scan['analysis_result'];
    final score = analysis?['overall_score'];
    final actionLabel = analysis?['action_label'];
    final createdAt = scan['created_at'] ?? '';
    final productName = scan['ocr_product_name'] ?? 'Untitled Scan';

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: ListTile(
        leading: CircleAvatar(
          backgroundColor: AppColors.primary.withAlpha(100),
          child: const Icon(Icons.receipt_long, color: AppColors.primary),
        ),
        title: Text(productName,
            style: const TextStyle(fontWeight: FontWeight.w600)),
        subtitle: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(_formatDate(createdAt),
                style: TextStyle(fontSize: 12, color: AppColors.textSecondary)),
            if (score != null)
              Text('Score: $score/100',
                  style: TextStyle(fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: _scoreColor(score))),
          ],
        ),
        trailing: actionLabel != null
            ? Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration: BoxDecoration(
                  color: _actionColor(actionLabel).withAlpha(30),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: _actionColor(actionLabel).withAlpha(100)),
                ),
                child: Text(actionLabel,
                    style: TextStyle(fontSize: 10,
                        fontWeight: FontWeight.w600,
                        color: _actionColor(actionLabel))),
              )
            : null,
        onTap: () {
          context.go('/history-detail?scanId=${scan['id']}');
        },
      ),
    );
  }

  String _formatDate(String? isoString) {
    if (isoString == null || isoString.isEmpty) return 'Unknown date';
    try {
      final date = DateTime.parse(isoString);
      return '${date.day}/${date.month}/${date.year} ${date.hour}:${date.minute.toString().padLeft(2, '0')}';
    } catch (_) {
      return isoString;
    }
  }

  Color _scoreColor(dynamic score) {
    final s = (score as num).toDouble();
    if (s >= 70) return AppColors.scoreGood;
    if (s >= 40) return AppColors.scoreMedium;
    return AppColors.scorePoor;
  }

  Color _actionColor(String label) {
    switch (label) {
      case 'Better Choice': return AppColors.scoreGood;
      case 'Occasional Choice': return AppColors.scoreMedium;
      case 'Not a Good Match': return AppColors.scorePoor;
      default: return AppColors.textSecondary;
    }
  }
}

class _RecentScansLoading extends StatelessWidget {
  const _RecentScansLoading();

  @override
  Widget build(BuildContext context) {
    return const Center(child: CircularProgressIndicator());
  }
}

class _RecentScansEmpty extends StatelessWidget {
  const _RecentScansEmpty();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(32),
      decoration: BoxDecoration(
        color: Colors.grey[100],
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.grey[200]!),
      ),
      child: Column(
        children: [
          Icon(Icons.history_rounded, size: 40, color: Colors.grey[400]),
          const SizedBox(height: 8),
          Text('No scans yet',
              style: TextStyle(
                  color: Colors.grey[500], fontWeight: FontWeight.w500)),
          const SizedBox(height: 4),
          Text('Your scan history will appear here.',
              style: TextStyle(fontSize: 13, color: Colors.grey[400])),
        ],
      ),
    );
  }
}

class _ErrorMessage extends StatelessWidget {
  const _ErrorMessage({required this.message});
  final String message;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.error.withAlpha(30),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.error.withAlpha(100)),
      ),
      child: Text(
        message,
        style: TextStyle(color: AppColors.error, fontSize: 13),
      ),
    );
  }
}

class _QuickActionRow extends StatelessWidget {
  const _QuickActionRow();

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: _QuickActionCard(
            icon: Icons.compare_arrows,
            label: 'Compare Products',
            color: AppColors.primary,
            onTap: () => context.go(Routes.alternatives),
          ),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: _QuickActionCard(
            icon: Icons.history,
            label: 'Scan History',
            color: AppColors.secondary,
            onTap: () => context.go(Routes.history),
          ),
        ),
      ],
    );
  }
}

class _QuickActionCard extends StatelessWidget {
  final IconData icon;
  final String label;
  final Color color;
  final VoidCallback onTap;

  const _QuickActionCard({
    required this.icon,
    required this.label,
    required this.color,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          color: color.withAlpha(30),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: color.withAlpha(100)),
        ),
        child: Column(
          children: [
            Icon(icon, size: 40, color: color),
            const SizedBox(height: 12),
            Text(
              label,
              style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: color,
              ),
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    );
  }
}
