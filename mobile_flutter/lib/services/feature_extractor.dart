import '../models/analysis_models.dart';

abstract interface class AudioFeatureExtractor {
  Future<VoiceFeaturePayload> extract(
    String localAudioPath, {
    required RecordingContext context,
  });
}

class SyntheticDemoFeatureExtractor implements AudioFeatureExtractor {
  @override
  Future<VoiceFeaturePayload> extract(
    String localAudioPath, {
    required RecordingContext context,
  }) async {
    return VoiceFeaturePayload(
      durationSec: 10,
      context: context,
      audioDeletedLocally: true,
      userId: 'demo_user_01',
      f0MeanHz: 145.2,
      f0StdHz: 18.7,
      f0MinHz: 96,
      f0MaxHz: 205.4,
      jitterLocalPct: 1.12,
      shimmerLocalPct: 3.45,
      hnrDb: 21.8,
      pauseRatio: 0.14,
      speechRateSyllablesPerSec: 4.3,
      mfccMean: List<double>.filled(13, 0),
    );
  }
}
