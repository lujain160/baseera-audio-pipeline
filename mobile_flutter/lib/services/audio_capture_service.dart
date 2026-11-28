import 'dart:async';
import 'dart:io';

import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';

abstract interface class AudioCaptureService {
  Future<String> captureTenSeconds({
    required void Function(int secondsRemaining) onCountdown,
  });

  Future<void> cancelCapture();

  Future<void> deleteRecording(String path);
}

class DeviceAudioCaptureService implements AudioCaptureService {
  DeviceAudioCaptureService({AudioRecorder? recorder})
    : _recorder = recorder ?? AudioRecorder();

  final AudioRecorder _recorder;
  Completer<void>? _captureCancellation;
  Completer<void>? _captureFinished;

  @override
  Future<String> captureTenSeconds({
    required void Function(int secondsRemaining) onCountdown,
  }) async {
    if (_captureFinished != null) {
      throw const AudioCaptureException('يوجد تسجيل صوتي قيد التنفيذ.');
    }
    final cancellation = Completer<void>();
    final finished = Completer<void>();
    _captureCancellation = cancellation;
    _captureFinished = finished;

    String? path;
    var recorderStarted = false;

    try {
      if (!await _recorder.hasPermission()) {
        throw const AudioCaptureException(
          'لم يُمنح التطبيق إذن استخدام الميكروفون.',
        );
      }
      if (!await _recorder.isEncoderSupported(AudioEncoder.wav)) {
        throw const AudioCaptureException(
          'تسجيل WAV غير مدعوم على هذا الجهاز.',
        );
      }
      if (cancellation.isCompleted) {
        throw const AudioCaptureCancelledException();
      }

      final directory = await getTemporaryDirectory();
      path =
          '${directory.path}/basira-${DateTime.now().microsecondsSinceEpoch}.wav';
      await _recorder.start(
        const RecordConfig(
          encoder: AudioEncoder.wav,
          sampleRate: 16000,
          numChannels: 1,
        ),
        path: path,
      );
      recorderStarted = true;

      for (var remaining = 10; remaining > 0; remaining--) {
        if (cancellation.isCompleted) {
          throw const AudioCaptureCancelledException();
        }
        onCountdown(remaining);
        await Future.any<void>([
          Future<void>.delayed(const Duration(seconds: 1)),
          cancellation.future,
        ]);
      }

      final recordedPath = await _recorder.stop().timeout(
        const Duration(seconds: 4),
        onTimeout: () => throw const AudioCaptureException(
          'تأخر إيقاف التسجيل الصوتي على النظام (تجاوز المهلة الزمنية).',
        ),
      );
      recorderStarted = false;
      onCountdown(0);

      if (cancellation.isCompleted) {
        path = recordedPath ?? path;
        throw const AudioCaptureCancelledException();
      }

      if (recordedPath == null || recordedPath.isEmpty) {
        throw const AudioCaptureException('لم ينتج عن التسجيل ملف صوت صالح.');
      }
      return recordedPath;
    } catch (_) {
      try {
        if (recorderStarted) {
          await _recorder.cancel().timeout(const Duration(seconds: 2));
        }
      } finally {
        if (path != null) await deleteRecording(path);
      }
      rethrow;
    } finally {
      _captureCancellation = null;
      _captureFinished = null;
      if (!finished.isCompleted) finished.complete();
    }
  }

  @override
  Future<void> cancelCapture() async {
    final cancellation = _captureCancellation;
    final finished = _captureFinished;
    if (cancellation == null || finished == null) return;

    if (!cancellation.isCompleted) cancellation.complete();
    await finished.future;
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

class AudioCaptureCancelledException implements Exception {
  const AudioCaptureCancelledException();
}
