import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

import '../models/analysis_models.dart';

class ApiException implements Exception {
  const ApiException(this.message, {this.code});

  final String message;
  final String? code;

  @override
  String toString() => message;
}

class ApiService {
  ApiService({required String baseUrl, http.Client? client})
    : _baseUrl = baseUrl.replaceFirst(RegExp(r'/$'), ''),
      _client = client ?? http.Client();

  final String _baseUrl;
  final http.Client _client;

  Future<AnalysisResult> analyze(VoiceFeaturePayload features) async {
    final response = await _client.post(
      Uri.parse('$_baseUrl/analyze-features'),
      headers: const {'content-type': 'application/json'},
      body: jsonEncode(features.toJson()),
    );
    if (response.statusCode != 200) {
      throw _apiError(response);
    }

    try {
      final decoded = jsonDecode(response.body);
      if (decoded is! Map<String, dynamic>) {
        throw const FormatException('Expected an analysis object.');
      }
      return AnalysisResult.fromJson(decoded);
    } on FormatException catch (error) {
      throw ApiException('استجابة التحليل غير صالحة: ${error.message}');
    } on TypeError catch (error) {
      throw ApiException('استجابة التحليل غير مكتملة: $error');
    }
  }

  Future<Uint8List> downloadReport(String analysisId) async {
    final response = await _client.post(
      Uri.parse('$_baseUrl/report/pdf'),
      headers: const {'content-type': 'application/json'},
      body: jsonEncode({'analysis_id': analysisId}),
    );
    if (response.statusCode != 200) {
      throw _apiError(response);
    }
    if (!response.headers['content-type'].toString().contains('application/pdf') ||
        response.bodyBytes.isEmpty) {
      throw const ApiException('استجابة التقرير ليست ملف PDF صالحًا.');
    }
    return response.bodyBytes;
  }

  ApiException _apiError(http.Response response) {
    try {
      final decoded = jsonDecode(response.body);
      final error = decoded is Map<String, dynamic> ? decoded['error'] : null;
      if (error is Map<String, dynamic>) {
        final message = error['message_ar'];
        final code = error['code'];
        if (message is String && message.isNotEmpty) {
          return ApiException(message, code: code is String ? code : null);
        }
      }
    } on FormatException {
      // Use the status code below when the server response is not JSON.
    }
    return ApiException('تعذّر إكمال الطلب (HTTP ${response.statusCode}).');
  }

  void close() => _client.close();
}
