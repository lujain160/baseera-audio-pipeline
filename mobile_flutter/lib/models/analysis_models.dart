enum RecordingContext {
  normal('normal'),
  afterExercise('after_exercise'),
  temporaryCold('temporary_cold');

  const RecordingContext(this.apiValue);

  final String apiValue;
}

class VoiceFeaturePayload {
  const VoiceFeaturePayload({
    required this.durationSec,
    required this.context,
    required this.audioDeletedLocally,
    this.userId,
    this.f0MeanHz,
    this.f0StdHz,
    this.f0MinHz,
    this.f0MaxHz,
    this.jitterLocalPct,
    this.shimmerLocalPct,
    this.hnrDb,
    this.voicedFraction,
    this.pauseRatio,
    this.speechRateSyllablesPerSec,
    this.mfccMean,
  });

  final double durationSec;
  final RecordingContext context;
  final bool audioDeletedLocally;
  final String? userId;
  final double? f0MeanHz;
  final double? f0StdHz;
  final double? f0MinHz;
  final double? f0MaxHz;
  final double? jitterLocalPct;
  final double? shimmerLocalPct;
  final double? hnrDb;
  final double? voicedFraction;
  final double? pauseRatio;
  final double? speechRateSyllablesPerSec;
  final List<double>? mfccMean;

  Map<String, Object?> toJson() => {
    'duration_sec': durationSec,
    'context_tag': context.apiValue,
    'audio_deleted_locally': audioDeletedLocally,
    if (userId != null) 'user_id': userId,
    if (f0MeanHz != null) 'f0_mean_hz': f0MeanHz,
    if (f0StdHz != null) 'f0_std_hz': f0StdHz,
    if (f0MinHz != null) 'f0_min_hz': f0MinHz,
    if (f0MaxHz != null) 'f0_max_hz': f0MaxHz,
    if (jitterLocalPct != null) 'jitter_local_pct': jitterLocalPct,
    if (shimmerLocalPct != null) 'shimmer_local_pct': shimmerLocalPct,
    if (hnrDb != null) 'hnr_db': hnrDb,
    if (voicedFraction != null) 'voiced_fraction': voicedFraction,
    if (pauseRatio != null) 'pause_ratio': pauseRatio,
    if (speechRateSyllablesPerSec != null)
      'speech_rate_syllables_per_sec': speechRateSyllablesPerSec,
    if (mfccMean != null) 'mfcc_mean': mfccMean,
  };
}

class AnalysisResult {
  const AnalysisResult({
    required this.analysisId,
    required this.score,
    required this.band,
    required this.simulated,
    required this.summaryAr,
    required this.detailsAr,
    required this.nextStepsAr,
    required this.disclaimerAr,
  });

  final String analysisId;
  final double score;
  final String band;
  final bool simulated;
  final String summaryAr;
  final List<String> detailsAr;
  final List<String> nextStepsAr;
  final String disclaimerAr;

  factory AnalysisResult.fromJson(Map<String, dynamic> json) {
    final model = _requiredMap(json, 'model');
    final signal = _requiredMap(json, 'signal');
    final interpretation = _requiredMap(json, 'interpretation');
    return AnalysisResult(
      analysisId: _requiredString(json, 'analysis_id'),
      score: _requiredNumber(signal, 'score').toDouble(),
      band: _requiredString(signal, 'band'),
      simulated: model['simulated'] as bool,
      summaryAr: _requiredString(interpretation, 'summary_ar'),
      detailsAr: _requiredStringList(interpretation, 'details_ar'),
      nextStepsAr: _requiredStringList(interpretation, 'next_steps_ar'),
      disclaimerAr: _requiredString(json, 'medical_disclaimer_ar'),
    );
  }
}

Map<String, dynamic> _requiredMap(Map<String, dynamic> json, String key) {
  final value = json[key];
  if (value is Map<String, dynamic>) return value;
  throw FormatException('Expected object at "$key".');
}

String _requiredString(Map<String, dynamic> json, String key) {
  final value = json[key];
  if (value is String && value.isNotEmpty) return value;
  throw FormatException('Expected non-empty string at "$key".');
}

num _requiredNumber(Map<String, dynamic> json, String key) {
  final value = json[key];
  if (value is num) return value;
  throw FormatException('Expected number at "$key".');
}

List<String> _requiredStringList(Map<String, dynamic> json, String key) {
  final value = json[key];
  if (value is List<dynamic> && value.every((item) => item is String)) {
    return value.cast<String>();
  }
  throw FormatException('Expected a string list at "$key".');
}
