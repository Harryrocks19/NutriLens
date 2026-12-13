import 'package:dio/dio.dart';
import '../utils/app_constants.dart';

class ApiException implements Exception {
  const ApiException({required this.code, required this.message, this.statusCode});
  final String code;
  final String message;
  final int? statusCode;

  @override
  String toString() => 'ApiException($code): $message';
}

class ApiClient {
  ApiClient({String? baseUrl, String? token, required this.onTokenRefresh}) {
    _dio = Dio(
      BaseOptions(
        baseUrl: baseUrl ?? AppConstants.apiBaseUrl,
        connectTimeout: const Duration(seconds: 10),
        receiveTimeout: const Duration(seconds: 30),
        headers: {'Content-Type': 'application/json'},
      ),
    );

    _dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) {
          if (token != null) {
            options.headers['Authorization'] = 'Bearer $token';
          }
          handler.next(options);
        },
        onError: (DioException error, ErrorInterceptorHandler handler) async {
          // Auto-refresh on 401 for authenticated clients
          if (error.response?.statusCode == 401 && token != null) {
            try {
              final newToken = await onTokenRefresh();
              if (newToken != null) {
                final opts = error.requestOptions;
                opts.headers['Authorization'] = 'Bearer $newToken';
                final retry = await _dio.fetch(opts);
                handler.resolve(retry);
                return;
              }
            } catch (_) {
              // Refresh failed — fall through to error
            }
          }
          handler.next(error);
        },
      ),
    );
  }

  /// Callback to refresh the access token using the stored refresh token.
  final Future<String?> Function() onTokenRefresh;

  late final Dio _dio;

  /// Public accessor for multipart uploads (e.g., image upload).
  Dio get dio => _dio;

  Future<Map<String, dynamic>> post(String path, Map<String, dynamic> body) async {
    try {
      final response = await _dio.post<Map<String, dynamic>>(path, data: body);
      return response.data!;
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  Future<Map<String, dynamic>> get(String path) async {
    try {
      final response = await _dio.get<Map<String, dynamic>>(path);
      return response.data!;
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  Future<Map<String, dynamic>> put(String path, Map<String, dynamic> body) async {
    try {
      final response = await _dio.put<Map<String, dynamic>>(path, data: body);
      return response.data!;
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  Future<Map<String, dynamic>> patch(String path, Map<String, dynamic> body) async {
    try {
      final response = await _dio.patch<Map<String, dynamic>>(path, data: body);
      return response.data!;
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  Future<void> delete(String path) async {
    try {
      await _dio.delete<dynamic>(path);
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  ApiException _mapError(DioException e) {
    final data = e.response?.data;
    if (data is Map && data['error'] != null) {
      final err = data['error'] as Map;
      return ApiException(
        code: err['code']?.toString() ?? 'UNKNOWN',
        message: err['message']?.toString() ?? 'An error occurred.',
        statusCode: e.response?.statusCode,
      );
    }
    if (e.type == DioExceptionType.connectionTimeout ||
        e.type == DioExceptionType.receiveTimeout ||
        e.type == DioExceptionType.connectionError) {
      return const ApiException(
        code: 'NETWORK_ERROR',
        message: 'Could not connect to the server. Check your connection.',
      );
    }
    return ApiException(
      code: 'UNKNOWN',
      message: e.message ?? 'An unexpected error occurred.',
      statusCode: e.response?.statusCode,
    );
  }
}
