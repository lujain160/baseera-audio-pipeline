import 'package:basira_mobile/models/analysis_models.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('feature payload follows the backend contract and contains no audio', () {
    const payload = VoiceFeaturePayload(
      durationSec: 10,
      context: RecordingContext.afterExercise,
      audioDeletedLocally: true,
      userId: 'demo_user_01',
      f0MeanHz: 145.2,
      jitterLocalPct: 1.12,
    );

    expect(payload.toJson(), {
      'duration_sec': 10,
      'context_tag': 'after_exercise',
      'audio_deleted_locally': true,
      'user_id': 'demo_user_01',
      'f0_mean_hz': 145.2,
      'jitter_local_pct': 1.12,
    });
    expect(payload.toJson().keys, isNot(contains('audio')));
  });

  test('analysis response preserves simulated status and disclaimer', () {
    final result = AnalysisResult.fromJson({
      'analysis_id': 'abc123',
      'model': {'simulated': true},
      'signal': {'score': 0.4, 'band': 'moderate'},
      'interpretation': {
        'summary_ar': 'ملخص توضيحي',
        'details_ar': ['تفصيل'],
        'next_steps_ar': ['خطوة'],
      },
      'medical_disclaimer_ar': 'ليست نتيجة تشخيصية.',
    });

    expect(result.simulated, isTrue);
    expect(result.score, 0.4);
    expect(result.disclaimerAr, 'ليست نتيجة تشخيصية.');
  });

  test('analysis response rejects incomplete payloads', () {
    expect(
      () => AnalysisResult.fromJson({'analysis_id': 'abc123'}),
      throwsFormatException,
    );
  });
}
