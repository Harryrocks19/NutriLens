import 'package:dio/dio.dart';

import 'api_client.dart';

class OcrRepository {
  const OcrRepository(this._client);
  final ApiClient _client;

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