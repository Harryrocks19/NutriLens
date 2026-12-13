import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/providers.dart';
import '../../core/theme/app_theme.dart';

class HistoryScreen extends ConsumerStatefulWidget {
  const HistoryScreen({super.key});

  @override
  ConsumerState<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends ConsumerState<HistoryScreen> {
  final _scrollController = ScrollController();
  bool _loading = false;
  bool _hasMore = true;
  String? _nextCursor;
  List<Map<String, dynamic>> _scans = [];
  String? _error;
  bool _refreshing = false;

  @override
  void initState() {
    super.initState();
    _loadScans();
    _scrollController.addListener(_onScroll);
  }

  @override
  void dispose() {
    _scrollController.dispose();
    super.dispose();
  }

  void _onScroll() {
    if (_scrollController.position.pixels >=
            _scrollController.position.maxScrollExtent - 200 &&
        !_loading &&
        _hasMore) {
      _loadScans(more: true);
    }
  }

  Future<void> _loadScans({bool more = false}) async {
    if (_loading || (!more && _refreshing)) return;
    if (!more) {
      setState(() => _refreshing = true);
      _nextCursor = null;
      _scans = [];
    } else {
      setState(() => _loading = true);
    }

    final repo = ref.read(ocrRepositoryProvider);
    if (repo == null) {
      setState(() {
        _loading = false;
        _refreshing = false;
        _error = 'Not authenticated.';
      });
      return;
    }

    try {
      final res = await repo.getScans(
        limit: 20,
        cursor: more ? _nextCursor : null,
      );
      if (!mounted) return;
      final data = res['data'];
      final newScans = List<Map<String, dynamic>>.from(data['scans'] ?? []);
      setState(() {
        if (more) {
          _scans.addAll(newScans);
        } else {
          _scans = newScans;
        }
        _nextCursor = data['next_cursor'];
        _hasMore = data['has_more'] ?? false;
        _loading = false;
        _refreshing = false;
        _error = null;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _refreshing = false;
        _error = e.toString();
      });
    }
  }

  Future<void> _deleteScan(String scanId, int index) async {
    setState(() {
      _scans.removeAt(index);
    });
    final repo = ref.read(ocrRepositoryProvider);
    if (repo == null) return;
    try {
      await repo.deleteScan(scanId);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Scan deleted.')),
      );
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _loadScans();
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Failed to delete: $e')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Scan History'),
        actions: [
          if (_refreshing)
            const Padding(
              padding: EdgeInsets.all(8),
              child: SizedBox(
                width: 20,
                height: 20,
                child: CircularProgressIndicator(strokeWidth: 2),
              ),
            ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _loadScans,
        child: _scans.isEmpty && !_loading && !_refreshing
            ? Center(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    const Icon(Icons.history_rounded,
                        size: 64, color: AppColors.textSecondary),
                    const SizedBox(height: 16),
                    Text(
                      _error != null ? 'Error loading history' : 'No scans yet',
                      style: const TextStyle(
                          fontSize: 18, fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      _error ??
                          'No scans have been performed yet.',
                      style: TextStyle(color: AppColors.textSecondary),
                    ),
                  ],
                ),
              )
            : ListView.builder(
                controller: _scrollController,
                itemCount: _scans.length + (_hasMore ? 1 : 0),
                itemBuilder: (context, index) {
                  if (index == _scans.length) {
                    return const Padding(
                      padding: EdgeInsets.all(16),
                      child: Center(
                        child: CircularProgressIndicator(),
                      ),
                    );
                  }
                  final scan = _scans[index];
                  return _scanItem(scan, index);
                },
              ),
      ),
    );
  }

  Widget _scanItem(Map<String, dynamic> scan, int index) {
    final analysis = scan['analysis_result'];
    final score = analysis?['overall_score'];
    final actionLabel = analysis?['action_label'];
    final createdAt = scan['created_at'] ?? '';
    final productName = scan['ocr_product_name'] ?? 'Untitled Scan';

    return Dismissible(
      key: Key(scan['id'] ?? index.toString()),
      onDismissed: (direction) => _deleteScan(scan['id'], index),
      background: Container(
        color: AppColors.error,
        alignment: Alignment.centerRight,
        padding: const EdgeInsets.only(right: 20),
        child: const Icon(Icons.delete, color: Colors.white),
      ),
      child: ListTile(
        leading: CircleAvatar(
          backgroundColor: AppColors.primary.withAlpha(100),
          child: const Icon(Icons.receipt_long, color: AppColors.primary),
        ),
        title: Text(
          productName,
          style: const TextStyle(fontWeight: FontWeight.w600),
        ),
        subtitle: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(_formatDate(createdAt),
                style: TextStyle(fontSize: 12, color: AppColors.textSecondary)),
            if (score != null)
              Text(
                'Score: $score/100',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: _scoreColor(score),
                ),
              ),
          ],
        ),
        trailing: actionLabel != null
            ? Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration: BoxDecoration(
                  color: _actionColor(actionLabel).withAlpha(30),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(
                      color: _actionColor(actionLabel).withAlpha(100)),
                ),
                child: Text(
                  actionLabel,
                  style: TextStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w600,
                    color: _actionColor(actionLabel),
                  ),
                ),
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
