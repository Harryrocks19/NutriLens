import 'api_client.dart';

class UserRepository {
  const UserRepository(this._client);
  final ApiClient _client;

  Future<Map<String, dynamic>> getMe() async {
    final res = await _client.get('/api/v1/me');
    return res['data'] as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> patchMe(Map<String, dynamic> data) async {
    final res = await _client.patch('/api/v1/me', data);
    return res['data'] as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> getPreferences() async {
    final res = await _client.get('/api/v1/me/preferences');
    return res['data'] as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> updatePreferences(Map<String, dynamic> prefs) async {
    final res = await _client.put('/api/v1/me/preferences', prefs);
    return res['data'] as Map<String, dynamic>;
  }
}
