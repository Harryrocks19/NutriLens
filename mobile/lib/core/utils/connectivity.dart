import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/providers.dart';

/// Simple connectivity checker that pings the API.
/// Falls back to assuming online if the check itself fails.
final connectivityProvider = Provider<bool>((ref) {
  // Synchronous provider — returns true by default.
  // The async check is in connectivityStatusProvider.
  return true;
});

/// Async connectivity status. Returns false if the API is unreachable.
final connectivityStatusProvider = FutureProvider<bool>((ref) async {
  final client = ref.read(apiClientProvider);
  try {
    await client.get('/api/v1/health');
    return true;
  } catch (_) {
    return false;
  }
});

/// A widget that shows an offline banner when there's no connection.
class OfflineBanner extends ConsumerWidget {
  const OfflineBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final async = ref.watch(connectivityStatusProvider);
    return async.when(
      data: (online) => online
          ? const SizedBox.shrink()
          : Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 16),
              color: Colors.amber[800],
              child: const Row(
                children: [
                  Icon(Icons.wifi_off, color: Colors.white, size: 20),
                  SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'You appear to be offline. Some features may be limited.',
                      style: TextStyle(color: Colors.white, fontSize: 13),
                    ),
                  ),
                ],
              ),
            ),
      loading: () => const SizedBox.shrink(),
      error: (e, s) => const SizedBox.shrink(),
    );
  }
}