import 'api_client.dart';

class AuthTokens {
  const AuthTokens({required this.accessToken, required this.refreshToken});
  final String accessToken;
  final String refreshToken;
}

class AuthRepository {
  const AuthRepository(this._client);
  final ApiClient _client;

  Future<AuthTokens> register(String email, String password) async {
    final res = await _client.post('/api/v1/auth/register', {
      'email': email,
      'password': password,
    });
    return _parseTokens(res['data'] as Map<String, dynamic>);
  }

  Future<AuthTokens> login(String email, String password) async {
    final res = await _client.post('/api/v1/auth/login', {
      'email': email,
      'password': password,
    });
    return _parseTokens(res['data'] as Map<String, dynamic>);
  }

  Future<AuthTokens> refreshToken(String refreshToken) async {
    final res = await _client.post('/api/v1/auth/refresh', {
      'refresh_token': refreshToken,
    });
    return _parseTokens(res['data'] as Map<String, dynamic>);
  }

  Future<void> logout(String accessToken) async {
    final authed = ApiClient(token: accessToken, onTokenRefresh: () async => null);
    await authed.post('/api/v1/auth/logout', {});
  }

  Future<Map<String, dynamic>> getMe(String token) async {
    final authed = ApiClient(token: token, onTokenRefresh: () async => null);
    final res = await authed.get('/api/v1/me');
    return res['data'] as Map<String, dynamic>;
  }

  AuthTokens _parseTokens(Map<String, dynamic> data) {
    return AuthTokens(
      accessToken: data['access_token'] as String,
      refreshToken: data['refresh_token'] as String,
    );
  }
}
