import 'dart:convert';

import 'package:basira_mobile/models/analysis_models.dart';
import 'package:basira_mobile/services/api_service.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test('analyze sends only feature JSON and parses the response', () async {
    late http.Request request;
    final client = MockClient((incoming) async {
      request = incoming;
      return http.Response(
        jsonEncode({
          'analysis_id': 'analysis-1',
          'model': {'simulated': true},
          'signal': {'score': 0.25, 'band': 'low'},
          'interpretation': {
            'summary_ar': 'ملخص',
            'details_ar': <String>[],
            'next_steps_ar': <String>[],
          },
          'medical_disclaimer_ar': 'غير تشخيصي',
        }),
        200,
        headers: {'content-type': 'application/json'},
      );
    });
    final service = ApiService(baseUrl: 'http://example.test/', client: client);
    const features = VoiceFeaturePayload(
      durationSec: 10,
      context: RecordingContext.normal,
      audioDeletedLocally: true,
      f0MeanHz: 145,
      jitterLocalPct: 1.1,
      hnrDb: 20,
    );

    final result = await service.analyze(features);

    expect(request.url.path, '/analyze-features');
    expect(jsonDecode(request.body)['audio_deleted_locally'], isTrue);
    expect(request.body, isNot(contains('raw_audio')));
    expect(result.analysisId, 'analysis-1');
    expect(result.simulated, isTrue);
    client.close();
  });

  test('API errors are surfaced to the caller', () async {
    final service = ApiService(
      baseUrl: 'http://example.test',
      client: MockClient(
        (_) async => http.Response(
          jsonEncode({
            'error': {'code': 'analysis_model_not_configured', 'message_ar': 'النموذج غير مهيأ.'},
          }),
          503,
          headers: {'content-type': 'application/json'},
        ),
      ),
    );

    await expectLater(
      service.analyze(
        const VoiceFeaturePayload(
          durationSec: 10,
          context: RecordingContext.normal,
          audioDeletedLocally: true,
          f0MeanHz: 145,
          jitterLocalPct: 1.1,
          hnrDb: 20,
        ),
      ),
      throwsA(
        isA<ApiException>().having(
          (error) => error.message,
          'message',
          'النموذج غير مهيأ.',
        ),
      ),
    );
    service.close();
  });
}
