import 'dart:async';

import 'package:basira_mobile/main.dart' show BasiraApp;
import 'package:basira_mobile/screens/home_screen.dart';
import 'package:basira_mobile/services/api_service.dart';
import 'package:basira_mobile/services/audio_capture_service.dart';
import 'package:basira_mobile/services/feature_extractor.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

class _UnusedAudioCaptureService implements AudioCaptureService {
  @override
  Future<String> captureTenSeconds({
    required void Function(int secondsRemaining) onCountdown,
  }) {
    throw StateError(
      'Audio capture must not start without a feature extractor.',
    );
  }

  @override
  Future<void> cancelCapture() async {}

  @override
  Future<void> deleteRecording(String path) async {}
}

class _TestAudioCaptureService implements AudioCaptureService {
  int deleteCount = 0;

  @override
  Future<String> captureTenSeconds({
    required void Function(int secondsRemaining) onCountdown,
  }) async {
    return 'temporary-sample.wav';
  }

  @override
  Future<void> cancelCapture() async {}

  @override
  Future<void> deleteRecording(String path) async {
    deleteCount++;
  }
}

class _CancellableAudioCaptureService implements AudioCaptureService {
  final Completer<String> _capture = Completer<String>();
  bool cancelled = false;

  @override
  Future<String> captureTenSeconds({
    required void Function(int secondsRemaining) onCountdown,
  }) {
    onCountdown(10);
    return _capture.future;
  }

  @override
  Future<void> cancelCapture() async {
    cancelled = true;
    _capture.completeError(const AudioCaptureCancelledException());
  }

  @override
  Future<void> deleteRecording(String path) async {}
}

void main() {
  testWidgets('production analysis stays disabled without local DSP', (
    tester,
  ) async {
    final apiService = ApiService(
      baseUrl: 'http://example.test',
      client: MockClient((_) async => throw StateError('Unexpected API call')),
    );
    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          demoMode: false,
          apiService: apiService,
          audioCaptureService: _UnusedAudioCaptureService(),
          featureExtractor: null,
          isDarkMode: false,
          seedColor: const Color(0xff607d8b),
          onToggleTheme: () {},
          onColorSelected: (_) {},
        ),
      ),
    );

    expect(
      find.textContaining('استخراج الخصائص الصوتية محليًا غير مهيأ'),
      findsOneWidget,
    );
    final recordButton = tester.widget<FilledButton>(find.byType(FilledButton));
    expect(recordButton.onPressed, isNull);
    final importButton = tester.widget<OutlinedButton>(
      find.widgetWithText(OutlinedButton, 'اختيار تسجيل صوتي محفوظ'),
    );
    expect(importButton.onPressed, isNull);
    apiService.close();
  });

  testWidgets('theme button switches from light to dark mode', (tester) async {
    final apiService = ApiService(
      baseUrl: 'http://example.test',
      client: MockClient((_) async => throw StateError('Unexpected API call')),
    );
    await tester.pumpWidget(
      BasiraApp(
        demoMode: false,
        apiService: apiService,
        audioCaptureService: _UnusedAudioCaptureService(),
        featureExtractor: null,
      ),
    );

    final app = tester.widget<MaterialApp>(find.byType(MaterialApp));
    expect(app.themeMode, ThemeMode.light);
    expect(
      app.theme!.colorScheme.primary,
      ColorScheme.fromSeed(seedColor: const Color(0xff607d8b)).primary,
    );
    final filledButtonStyle = app.theme!.filledButtonTheme.style!;
    expect(
      filledButtonStyle.elevation!.resolve({WidgetState.hovered}),
      greaterThan(filledButtonStyle.elevation!.resolve({})!),
    );
    expect(
      filledButtonStyle.shadowColor!.resolve({}),
      app.theme!.colorScheme.shadow,
    );
    await tester.tap(find.byTooltip('التبديل إلى الوضع الداكن'));
    await tester.pumpAndSettle();
    expect(
      tester.widget<MaterialApp>(find.byType(MaterialApp)).themeMode,
      ThemeMode.dark,
    );
    expect(find.byTooltip('التبديل إلى الوضع الفاتح'), findsOneWidget);
    apiService.close();
  });

  testWidgets('color palette updates light and dark themes', (tester) async {
    final apiService = ApiService(
      baseUrl: 'http://example.test',
      client: MockClient((_) async => throw StateError('Unexpected API call')),
    );
    await tester.pumpWidget(
      BasiraApp(
        demoMode: false,
        apiService: apiService,
        audioCaptureService: _UnusedAudioCaptureService(),
        featureExtractor: null,
      ),
    );

    await tester.tap(find.byTooltip('اختيار لون الواجهة'));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('أخضر'));
    await tester.pumpAndSettle();

    final app = tester.widget<MaterialApp>(find.byType(MaterialApp));
    expect(
      app.theme!.colorScheme.primary,
      ColorScheme.fromSeed(seedColor: const Color(0xff388e3c)).primary,
    );
    expect(
      app.darkTheme!.colorScheme.primary,
      ColorScheme.fromSeed(
        seedColor: const Color(0xff388e3c),
        brightness: Brightness.dark,
      ).primary,
    );
    apiService.close();
  });

  testWidgets('recording status stays until dismissed without keeping audio', (
    tester,
  ) async {
    final apiService = ApiService(
      baseUrl: 'http://example.test',
      client: MockClient((_) async => throw StateError('Unexpected API call')),
    );
    final audioCaptureService = _TestAudioCaptureService();
    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          demoMode: true,
          apiService: apiService,
          audioCaptureService: audioCaptureService,
          featureExtractor: SyntheticDemoFeatureExtractor(),
          isDarkMode: false,
          seedColor: const Color(0xff607d8b),
          onToggleTheme: () {},
          onColorSelected: (_) {},
        ),
      ),
    );

    await tester.tap(find.byType(FilledButton));
    await tester.pumpAndSettle();

    expect(find.text('حالة التسجيل'), findsOneWidget);
    expect(audioCaptureService.deleteCount, 1);
    await tester.tap(find.byTooltip('حذف توضيح حالة التسجيل'));
    await tester.pumpAndSettle();
    expect(find.text('حالة التسجيل'), findsNothing);
    apiService.close();
  });

  testWidgets('user can stop a recording before the countdown ends', (
    tester,
  ) async {
    final apiService = ApiService(
      baseUrl: 'http://example.test',
      client: MockClient((_) async => throw StateError('Unexpected API call')),
    );
    final audioCaptureService = _CancellableAudioCaptureService();
    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          demoMode: true,
          apiService: apiService,
          audioCaptureService: audioCaptureService,
          featureExtractor: SyntheticDemoFeatureExtractor(),
          isDarkMode: false,
          seedColor: const Color(0xff607d8b),
          onToggleTheme: () {},
          onColorSelected: (_) {},
        ),
      ),
    );

    await tester.tap(find.byType(FilledButton).first);
    await tester.pump();
    expect(find.text('إلغاء المعاينة'), findsOneWidget);

    await tester.ensureVisible(find.text('إلغاء المعاينة'));
    await tester.pump();
    await tester.tap(find.text('إلغاء المعاينة'));
    await tester.pumpAndSettle();

    expect(audioCaptureService.cancelled, isTrue);
    expect(find.text('إلغاء المعاينة'), findsNothing);
    expect(find.textContaining('حالة التسجيل'), findsNothing);
    apiService.close();
  });
}
