import 'package:dio/dio.dart';

import 'api_client.dart';

class OcrRepository {
  const OcrRepository(this._client);
  final ApiClient _client;

  Future<Map<String, dynamic>> createScan({required String inputType, String? barcode}) async {
    final body = <String, dynamic>{'input_type': inputType};
    if (barcode != null && barcode.isNotEmpty) {
      body['barcode'] = barcode;
    }
    final response = await _client.post('/api/v1/scans', body);
    return response;
  }

  Future<Map<String, dynamic>> uploadImage(String scanId, List<int> imageBytes, String filename) async {
    final multipartFile = MultipartFile(
      bytes: imageBytes,
      filename: filename,
    );
    final formData = FormData.fromMap({
      'file': await multipartFile.toDioMultipartFile(),
    });
    final response = await _client.dio.post<Map<String, dynamic>>(
      '/api/v1/scans/$scanId/image',
      data: formData,
      options: Options(contentType: 'multipart/form-data'),
    );
    return response.data!;
  }

  Future<Map<String, dynamic>> triggerOcr(String scanId) async {
    final response = await _client.post('/api/v1/scans/$scanId/ocr', {});
    return response;
  }

  Future<Map<String, dynamic>> confirmExtractedFields(String scanId, Map<String, dynamic> fields) async {
    final response = await _client.patch('/api/v1/scans/$scanId/extracted-fields', fields);
    return response;
  }

  Future<List<Map<String, dynamic>>> searchIngredients(String query) async {
    final response = await _client.get('/api/v1/ingredients/search?q=$query');
    return List<Map<String, dynamic>>.from(response as List<dynamic>);
  }

  Future<Map<String, dynamic>> getIngredient(String ingredientId) async {
    final response = await _client.get('/api/v1/ingredients/$ingredientId');
    return response;
  }

  Future<Map<String, dynamic>> normalizeScanIngredients(String scanId) async {
    final response = await _client.post('/api/v1/scans/$scanId/normalize-ingredients', {});
    return response;
  }

  Future<Map<String, dynamic>> analyzeScan(String scanId) async {
    final response = await _client.post('/api/v1/scans/$scanId/analyze', {});
    return response;
  }

  Future<Map<String, dynamic>> getAnalysis(String scanId) async {
    final response = await _client.get('/api/v1/scans/$scanId/analysis');
    return response;
  }

  Future<Map<String, dynamic>> getRecommendations(String productId) async {
    final response = await _client.get(
      '/api/v1/recommendations?product_id=$productId&limit=5',
    );
    return response;
  }

  Future<Map<String, dynamic>> compareProducts(String productAId, String productBId) async {
    final response = await _client.post(
      '/api/v1/recommendations/compare?product_a_id=$productAId&product_b_id=$productBId',
      {},
    );
    return response;
  }

  Future<Map<String, dynamic>> explainProduct(String scanId) async {
    final response = await _client.post(
      '/api/v1/explanations/product?scan_id=$scanId',
      {},
    );
    return response;
  }

  Future<Map<String, dynamic>> explainIngredient(String ingredientId) async {
    final response = await _client.post(
      '/api/v1/explanations/ingredient?ingredient_id=$ingredientId',
      {},
    );
    return response;
  }

  Future<Map<String, dynamic>> answerQuestion(String scanId, String question) async {
    final response = await _client.post(
      '/api/v1/explanations/question?scan_id=$scanId&question=$question',
      {},
    );
    return response;
  }

  Future<Map<String, dynamic>> getScans({
    int limit = 20,
    String? cursor,
    String? dateFrom,
    String? dateTo,
    String? status,
  }) async {
    final queryParams = <String, String>{'limit': limit.toString()};
    if (cursor != null) queryParams['cursor'] = cursor;
    if (dateFrom != null) queryParams['date_from'] = dateFrom;
    if (dateTo != null) queryParams['date_to'] = dateTo;
    if (status != null) queryParams['status'] = status;
    final queryString = queryParams.entries
        .map((e) => '${e.key}=${e.value}')
        .join('&');
    final path = '/api/v1/scans?$queryString';
    final response = await _client.get(path);
    return response;
  }

  Future<void> deleteScan(String scanId) async {
    await _client.delete('/api/v1/scans/$scanId');
  }

  Future<Map<String, dynamic>> getScan(String scanId) async {
    final response = await _client.get('/api/v1/scans/$scanId');
    return response;
  }

  Future<Map<String, dynamic>> personalizeScan(String scanId) async {
    final response = await _client.post(
      '/api/v1/scans/$scanId/personalize',
      {},
    );
    return response;
  }
}

class MultipartFile {
  final List<int> bytes;
  final String filename;

  MultipartFile({required this.bytes, required this.filename});

  Future<Map<String, dynamic>> toDioMultipartFile() async {
    return {
      'value': bytes,
      'filename': filename,
      'contentType': 'application/octet-stream',
    };
  }
}