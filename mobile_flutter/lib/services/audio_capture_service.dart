import 'dart:async';
import 'dart:io';

import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';

abstract interface class AudioCaptureService {
  Future<String> captureTenSeconds({
    required void Function(int secondsRemaining) onCountdown,
  });

  Future<void> deleteRecording(String path);
}

class DeviceAudioCaptureService implements AudioCaptureService {
  DeviceAudioCaptureService({AudioRecorder? recorder})
    : _recorder = recorder ?? AudioRecorder();

  final AudioRecorder _recorder;

  @override
  Future<String> captureTenSeconds({
    required void Function(int secondsRemaining) onCountdown,
  }) async {
    if (!await _recorder.hasPermission()) {
      throw const AudioCaptureException('لم يُمنح التطبيق إذن استخدام الميكروفون.');
    }
    if (!await _recorder.isEncoderSupported(AudioEncoder.wav)) {
      throw const AudioCaptureException('تسجيل WAV غير مدعوم على هذا الجهاز.');
    }

    final directory = await getTemporaryDirectory();
    final path =
        '${directory.path}/basira-${DateTime.now().microsecondsSinceEpoch}.wav';
    await _recorder.start(
      const RecordConfig(
        encoder: AudioEncoder.wav,
        sampleRate: 16000,
        numChannels: 1,
      ),
      path: path,
    );

    try {
      for (var remaining = 10; remaining > 0; remaining--) {
        onCountdown(remaining);
        await Future<void>.delayed(const Duration(seconds: 1));
      }
      final recordedPath = await _recorder.stop();
      if (recordedPath == null || recordedPath.isEmpty) {
        throw const AudioCaptureException('لم ينتج عن التسجيل ملف صوت صالح.');
      }
      return recordedPath;
    } catch (_) {
      await _recorder.cancel();
      await deleteRecording(path);
      rethrow;
    }
  }

  @override
  Future<void> deleteRecording(String path) async {
    final file = File(path);
    if (await file.exists()) {
      await file.delete();
    }
    if (await file.exists()) {
      throw const AudioCaptureException('تعذّر حذف التسجيل المؤقت من الجهاز.');
    }
  }

  Future<void> dispose() => _recorder.dispose();
}

class AudioCaptureException implements Exception {
  const AudioCaptureException(this.message);

  final String message;

  @override
  String toString() => message;
}
