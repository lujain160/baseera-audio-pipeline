import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../models/analysis_models.dart';
import '../services/api_service.dart';
import '../services/audio_capture_service.dart';
import '../services/feature_extractor.dart';

const _themeColors = <_ThemeColorChoice>[
  _ThemeColorChoice('رمادي مزرق', 'Blue grey', Color(0xff607d8b)),
  _ThemeColorChoice('أزرق', 'Blue', Color(0xff1976d2)),
  _ThemeColorChoice('نيلي', 'Indigo', Color(0xff3f51b5)),
  _ThemeColorChoice('فيروزي', 'Teal', Color(0xff00897b)),
  _ThemeColorChoice('أخضر', 'Green', Color(0xff388e3c)),
  _ThemeColorChoice('كهرماني', 'Amber', Color(0xffffb300)),
  _ThemeColorChoice('برتقالي', 'Orange', Color(0xffe64a19)),
  _ThemeColorChoice('وردي', 'Pink', Color(0xffc2185b)),
  _ThemeColorChoice('بنفسجي', 'Purple', Color(0xff7b1fa2)),
  _ThemeColorChoice('أحمر', 'Red', Color(0xffb71c1c)),
];

class _ThemeColorChoice {
  const _ThemeColorChoice(this.nameAr, this.nameEn, this.color);

  final String nameAr;
  final String nameEn;
  final Color color;
}

class _HeroStarPainter extends CustomPainter {
  const _HeroStarPainter({required this.color});

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1;

    for (final offset in const [
      Offset(0.12, 0.20),
      Offset(0.82, 0.18),
      Offset(0.20, 0.78),
      Offset(0.88, 0.72),
    ]) {
      final center = Offset(size.width * offset.dx, size.height * offset.dy);
      final radius = size.width * 0.012;
      canvas.drawLine(
        Offset(center.dx - radius, center.dy),
        Offset(center.dx + radius, center.dy),
        paint,
      );
      canvas.drawLine(
        Offset(center.dx, center.dy - radius),
        Offset(center.dx, center.dy + radius),
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _HeroStarPainter oldDelegate) =>
      oldDelegate.color != color;
}

class _CircuitPainter extends CustomPainter {
  const _CircuitPainter({required this.color});

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1;

    for (var i = 0; i < 8; i++) {
      final y = size.height * (0.18 + i * 0.09);
      final start = size.width * (i.isEven ? 0.04 : 0.12);
      final path = Path()
        ..moveTo(start, y)
        ..lineTo(size.width * (0.18 + i * 0.07), y)
        ..lineTo(size.width * (0.24 + i * 0.07), y + 18)
        ..lineTo(size.width * 0.82, y + 18);
      canvas.drawPath(path, paint);
    }

    final dotPaint = Paint()..color = color.withValues(alpha: 0.7);
    for (var i = 0; i < 16; i++) {
      final dx = size.width * ((i * 0.137) % 1);
      final dy = size.height * ((i * 0.293) % 1);
      canvas.drawCircle(Offset(dx, dy), 2, dotPaint);
    }
  }

  @override
  bool shouldRepaint(covariant _CircuitPainter oldDelegate) =>
      oldDelegate.color != color;
}

class HomeScreen extends StatefulWidget {
  const HomeScreen({
    required this.demoMode,
    required this.apiService,
    required this.audioCaptureService,
    required this.featureExtractor,
    required this.isDarkMode,
    required this.seedColor,
    required this.onToggleTheme,
    required this.onColorSelected,
    super.key,
  });

  final bool demoMode;
  final ApiService apiService;
  final AudioCaptureService audioCaptureService;
  final AudioFeatureExtractor? featureExtractor;
  final bool isDarkMode;
  final Color seedColor;
  final VoidCallback onToggleTheme;
  final ValueChanged<Color> onColorSelected;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  RecordingContext _context = RecordingContext.normal;
  AnalysisResult? _result;
  bool _isArabic = true;
  bool _busy = false;
  bool _stoppingRecording = false;
  bool _showRecordingStatus = false;
  int? _secondsRemaining;
  String? _error;

  String _text(String ar, String en) => _isArabic ? ar : en;

  Future<void> _showColorPicker() async {
    await showDialog<void>(
      context: context,
      builder: (dialogContext) => Directionality(
        textDirection: _isArabic ? TextDirection.rtl : TextDirection.ltr,
        child: AlertDialog(
          title: Text(_text('اختر لون الواجهة', 'Choose interface color')),
          content: Wrap(
            spacing: 10,
            runSpacing: 10,
            children: _themeColors.map((choice) {
              final isSelected = choice.color == widget.seedColor;
              final checkColor = choice.color.computeLuminance() > 0.5
                  ? Colors.black
                  : Colors.white;
              return InkWell(
                borderRadius: BorderRadius.circular(999),
                onTap: () {
                  widget.onColorSelected(choice.color);
                  Navigator.of(dialogContext).pop();
                },
                child: Tooltip(
                  message: _text(choice.nameAr, choice.nameEn),
                  child: Container(
                    width: 40,
                    height: 40,
                    decoration: BoxDecoration(
                      color: choice.color,
                      shape: BoxShape.circle,
                      border: Border.all(
                        color: isSelected
                            ? Theme.of(dialogContext).colorScheme.onSurface
                            : Theme.of(dialogContext)
                                  .colorScheme
                                  .outlineVariant,
                        width: isSelected ? 2.5 : 1,
                      ),
                    ),
                    child: isSelected
                        ? Icon(Icons.check, color: checkColor, size: 20)
                        : null,
                  ),
                ),
              );
            }).toList(),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: Text(_text('إغلاق', 'Close')),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _recordAndAnalyze() async {
    final extractor = widget.featureExtractor;
    if (extractor == null || _busy) return;
    setState(() {
      _busy = true;
      _error = null;
      _result = null;
    });

    String? audioPath;
    try {
      audioPath = await widget.audioCaptureService.captureTenSeconds(
        onCountdown: (remaining) {
          if (mounted) {
            setState(() {
              _secondsRemaining = remaining == 0 ? null : remaining;
            });
          }
        },
      );
      if (mounted) setState(() => _showRecordingStatus = true);
      final payload = await extractor.extract(audioPath, context: _context);
      await widget.audioCaptureService.deleteRecording(audioPath);
      audioPath = null;
      if (!payload.audioDeletedLocally) {
        throw const ApiException(
          'لم يؤكد التطبيق حذف التسجيل؛ أُوقف إرسال الخصائص.',
        );
      }
      final result = await widget.apiService.analyze(payload);
      if (mounted) setState(() => _result = result);
    } on AudioCaptureCancelledException {
      // The user intentionally stopped the recording.
    } catch (error) {
      if (mounted) {
        setState(() => _error = error.toString());
      }
    } finally {
      if (audioPath != null) {
        try {
          await widget.audioCaptureService.deleteRecording(audioPath);
        } catch (error) {
          if (mounted) setState(() => _error = error.toString());
        }
      }
      if (mounted) {
        setState(() {
          _busy = false;
          _secondsRemaining = null;
        });
      }
    }
  }

  Future<void> _stopRecording() async {
    if (!_busy || _secondsRemaining == null || _stoppingRecording) return;
    setState(() {
      _stoppingRecording = true;
      _error = null;
    });
    try {
      await widget.audioCaptureService.cancelCapture();
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    } finally {
      if (mounted) setState(() => _stoppingRecording = false);
    }
  }

  Future<void> _pickAudioAndAnalyze() async {
    final extractor = widget.featureExtractor;
    if (extractor == null || _busy) return;

    setState(() {
      _busy = true;
      _error = null;
      _result = null;
    });

    String? temporaryAudioPath;
    try {
      final selectedFiles = await FilePicker.pickFiles(type: FileType.audio);
      if (selectedFiles.isEmpty) return;
      final selectedFile = selectedFiles.single;
      final selectedPath = selectedFile.path;
      if (selectedPath == null) {
        throw const ApiException('تعذّر الوصول إلى الملف الصوتي المحدد.');
      }

      final extension = selectedFile.extension?.replaceAll(
        RegExp(r'[^a-zA-Z0-9]'),
        '',
      );
      final temporaryDirectory = await getTemporaryDirectory();
      temporaryAudioPath =
          '${temporaryDirectory.path}/basira-import-${DateTime.now().microsecondsSinceEpoch}'
          '${extension == null || extension.isEmpty ? '' : '.$extension'}';
      await File(selectedPath).copy(temporaryAudioPath);

      final payload = await extractor.extract(
        temporaryAudioPath,
        context: _context,
      );
      await widget.audioCaptureService.deleteRecording(temporaryAudioPath);
      temporaryAudioPath = null;
      if (!payload.audioDeletedLocally) {
        throw const ApiException(
          'لم يؤكد التطبيق حذف النسخة المؤقتة؛ أُوقف إرسال الخصائص.',
        );
      }

      final result = await widget.apiService.analyze(payload);
      if (mounted) setState(() => _result = result);
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    } finally {
      if (temporaryAudioPath != null) {
        try {
          await widget.audioCaptureService.deleteRecording(temporaryAudioPath);
        } catch (error) {
          if (mounted) setState(() => _error = error.toString());
        }
      }
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _shareReport() async {
    final result = _result;
    if (result == null || _busy) return;
    final renderObject = context.findRenderObject();
    final sharePositionOrigin = renderObject is RenderBox
        ? renderObject.localToGlobal(Offset.zero) & renderObject.size
        : null;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final pdf = await widget.apiService.downloadReport(result.analysisId);
      await SharePlus.instance.share(
        ShareParams(
          files: [XFile.fromData(pdf, mimeType: 'application/pdf')],
          fileNameOverrides: ['basira-report-${result.analysisId}.pdf'],
          subject: _text('تقرير بصيرة الصوتي', 'Basira voice report'),
          sharePositionOrigin: sharePositionOrigin,
        ),
      );
    } catch (error) {
      if (mounted) setState(() => _error = error.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    final result = _result;

    return Directionality(
      textDirection: _isArabic ? TextDirection.rtl : TextDirection.ltr,
      child: Scaffold(
        extendBodyBehindAppBar: false,
        appBar: AppBar(
          title: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                _text('بصيرة', 'Basira'),
                style: Theme.of(context).textTheme.titleLarge
                    ?.copyWith(fontWeight: FontWeight.w700),
              ),
              Text(
                widget.demoMode
                    ? _text('وضع العرض التجريبي', 'Demo mode')
                    : _text('التحليل الصوتي', 'Voice analysis'),
                style: Theme.of(context).textTheme.labelMedium
                    ?.copyWith(color: colorScheme.onSurfaceVariant),
              ),
            ],
          ),
          actions: [
            IconButton(
              onPressed: _showColorPicker,
              tooltip: _text('اختيار لون الواجهة', 'Choose interface color'),
              icon: const Icon(Icons.palette_outlined, size: 22),
            ),
            IconButton(
              onPressed: widget.onToggleTheme,
              tooltip: _text(
                widget.isDarkMode
                    ? 'التبديل إلى الوضع الفاتح'
                    : 'التبديل إلى الوضع الداكن',
                widget.isDarkMode
                    ? 'Switch to light mode'
                    : 'Switch to dark mode',
              ),
              icon: Icon(
                widget.isDarkMode
                    ? Icons.light_mode_outlined
                    : Icons.dark_mode_outlined,
                size: 22,
              ),
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 6),
              child: OutlinedButton(
                style: OutlinedButton.styleFrom(
                  minimumSize: const Size(0, 36),
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                ),
                onPressed: () => setState(() => _isArabic = !_isArabic),
                child: Text(_isArabic ? 'EN' : 'AR'),
              ),
            ),
          ],
        ),
        body: DecoratedBox(
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [Color(0xff07172d), Color(0xff0b2442), Color(0xff07172d)],
            ),
          ),
          child: LayoutBuilder(
            builder: (context, constraints) {
              final pagePadding = constraints.maxWidth > 900 ? 48.0 : 20.0;
              return Align(
                alignment: Alignment.topCenter,
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 900),
                  child: ListView(
                    padding: EdgeInsets.fromLTRB(
                      pagePadding,
                      18,
                      pagePadding,
                      36,
                    ),
                    children: [
                      _heroCard(context),
                      const SizedBox(height: 18),
                      if (widget.demoMode)
                        _notice(
                          context,
                          _text(
                            'وضع عرض تجريبي: التسجيل يُحذف ولا يُحلّل. تُرسل خصائص اصطناعية فقط، وقد يعيد الخادم نتيجة محاكاة.',
                            'Demo mode: the recording is deleted, not analyzed. Only synthetic features are sent; the server may return a simulated result.',
                          ),
                          Colors.deepOrange,
                          Icons.science_outlined,
                        )
                      else
                        _notice(
                          context,
                          _text(
                            'استخراج الخصائص الصوتية محليًا غير مهيأ بعد. لن يُرسل التطبيق تسجيلًا أو نتيجة بديلة.',
                            'On-device audio feature extraction is not configured. The app will not upload audio or substitute a result.',
                          ),
                          colorScheme.primary,
                          Icons.info_outline,
                        ),
                      if (_showRecordingStatus) ...[
                        const SizedBox(height: 8),
                        _recordingStatusCard(context),
                      ],
                      const SizedBox(height: 16),
                      _captureControlCard(context),
                      if (_error != null) ...[
                        const SizedBox(height: 16),
                        _notice(
                          context,
                          _error!,
                          colorScheme.error,
                          Icons.error_outline,
                        ),
                      ],
                      if (result != null) ...[
                        const SizedBox(height: 20),
                        _resultCard(context, result),
                        const SizedBox(height: 12),
                        OutlinedButton.icon(
                          onPressed: _busy ? null : _shareReport,
                          icon: const Icon(Icons.ios_share, size: 22),
                          label: Text(
                            _text('مشاركة تقرير PDF', 'Share PDF report'),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              );
            },
          ),
        ),
      ),
    );
  }

  Widget _heroCard(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;

    return ClipRRect(
      borderRadius: BorderRadius.circular(28),
      child: Container(
        height: 190,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(28),
          boxShadow: [
            BoxShadow(
              color: colorScheme.primary.withValues(alpha: 0.18),
              blurRadius: 24,
              offset: const Offset(0, 12),
            ),
          ],
        ),
        child: Stack(
          fit: StackFit.passthrough,
          children: [
            Positioned.fill(
              child: Image.asset(
                'assets/images/voice_recording_person.jpg',
                fit: BoxFit.cover,
                alignment: Alignment.center,
              ),
            ),
            Positioned.fill(
              child: DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.center,
                    end: Alignment.bottomRight,
                    colors: const [
                      Color(0x7a071a38),
                      Color(0x9a07152b),
                      Color(0x66111a31),
                    ],
                  ),
                ),
              ),
            ),
            Positioned.fill(
              child: IgnorePointer(
                child: DecoratedBox(
                  decoration: const BoxDecoration(
                    gradient: RadialGradient(
                      center: Alignment(0, -0.15),
                      radius: 0.95,
                      colors: [
                        Color(0x665daeff),
                        Color(0x203c78bd),
                        Color(0x00000000),
                      ],
                      stops: [0.0, 0.48, 1.0],
                    ),
                  ),
                ),
              ),
            ),
            Positioned.fill(
              child: CustomPaint(
                painter: _HeroStarPainter(
                  color: colorScheme.onPrimary.withValues(alpha: 0.38),
                ),
              ),
            ),
            Positioned.fill(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Align(
                  alignment: Alignment.center,
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 520),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      crossAxisAlignment: CrossAxisAlignment.center,
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          _text('بَصيرة | Baseera', 'Baseera | بَصيرة'),
                          style: Theme.of(context).textTheme.headlineSmall
                              ?.copyWith(
                                color: colorScheme.onPrimary,
                                fontWeight: FontWeight.w900,
                                height: 1.15,
                                letterSpacing: 0.4,
                              ),
                          textAlign: TextAlign.center,
                        ),
                        const SizedBox(height: 16),
                        Text(
                          _text(
                            'تحليل صوتي ذكي يحافظ على خصوصيتك',
                            'Smart voice analysis that protects your privacy',
                          ),
                          style: Theme.of(context).textTheme.bodyMedium
                              ?.copyWith(
                                color: colorScheme.onPrimary.withValues(
                                  alpha: 0.88,
                                ),
                                letterSpacing: 0.1,
                              ),
                          textAlign: TextAlign.center,
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
            Positioned(
              left: _isArabic ? 24 : null,
              right: _isArabic ? null : 24,
              bottom: 20,
              child: Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: colorScheme.onPrimary,
                  shape: BoxShape.circle,
                  boxShadow: [
                    BoxShadow(
                      color: Colors.black.withValues(alpha: 0.22),
                      blurRadius: 12,
                      offset: const Offset(0, 5),
                    ),
                  ],
                ),
                child: Icon(
                  _busy ? Icons.graphic_eq : Icons.mic_rounded,
                  color: colorScheme.primary,
                  size: 26,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _captureControlCard(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    final canRecord = widget.featureExtractor != null && !_busy;

    return ClipRRect(
      borderRadius: BorderRadius.circular(22),
      child: Container(
        decoration: BoxDecoration(
          gradient: const LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [Color(0xff102d50), Color(0xff091a33)],
          ),
          border: Border.all(
            color: colorScheme.primary.withValues(alpha: 0.38),
          ),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.38),
              blurRadius: 28,
              spreadRadius: 2,
              offset: const Offset(0, 14),
            ),
            BoxShadow(
              color: const Color(0xff54aaff).withValues(alpha: 0.10),
              blurRadius: 18,
              offset: const Offset(0, -4),
            ),
          ],
        ),
        child: Stack(
          children: [
            Positioned.fill(
              child: CustomPaint(
                painter: _CircuitPainter(
                  color: colorScheme.onPrimary.withValues(alpha: 0.09),
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Container(
                        width: 42,
                        height: 42,
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.12),
                          borderRadius: BorderRadius.circular(14),
                        ),
                        alignment: Alignment.center,
                        child: const Icon(
                          Icons.graphic_eq,
                          color: Colors.white,
                          size: 24,
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Text(
                          _text('جلسة التسجيل الصوتي', 'Voice capture session'),
                          style: Theme.of(context).textTheme.titleMedium
                              ?.copyWith(
                                color: Colors.white,
                                fontWeight: FontWeight.w800,
                              ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  Text(
                    _text('سياق التسجيل', 'Recording context'),
                    style: Theme.of(context).textTheme.labelLarge
                        ?.copyWith(color: Colors.white.withValues(alpha: 0.78)),
                  ),
                  const SizedBox(height: 8),
                  DropdownButtonFormField<RecordingContext>(
                    value: _context,
                    dropdownColor: const Color(0xff102d50),
                    style: const TextStyle(color: Colors.white),
                    decoration: InputDecoration(
                      filled: true,
                      fillColor: Colors.white.withValues(alpha: 0.08),
                      border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(14),
                        borderSide: const BorderSide(color: Color(0xff6aa8d8)),
                      ),
                      enabledBorder: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(14),
                        borderSide: const BorderSide(color: Color(0xff6aa8d8)),
                      ),
                    ),
                    items: [
                      DropdownMenuItem(
                        value: RecordingContext.normal,
                        child: Text(_text('عادي', 'Normal')),
                      ),
                      DropdownMenuItem(
                        value: RecordingContext.afterExercise,
                        child: Text(_text('بعد مجهود بدني', 'After exercise')),
                      ),
                      DropdownMenuItem(
                        value: RecordingContext.temporaryCold,
                        child: Text(
                          _text('أعراض زكام عابرة', 'Temporary cold symptoms'),
                        ),
                      ),
                    ],
                    onChanged: _busy
                        ? null
                        : (value) {
                            if (value != null) setState(() => _context = value);
                          },
                  ),
                  const SizedBox(height: 22),
                  Center(
                    child: Column(
                      children: [
                        Container(
                          width: 96,
                          height: 96,
                          transform: Matrix4.translationValues(0, -8, 0),
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            gradient: const RadialGradient(
                              colors: [Color(0xff73bbff), Color(0xff1f73b8)],
                            ),
                            border: Border.all(
                              color: Colors.white.withValues(alpha: 0.42),
                              width: 3,
                            ),
                            boxShadow: [
                              BoxShadow(
                                color: const Color(0xff54aaff)
                                    .withValues(alpha: 0.36),
                                blurRadius: 24,
                                spreadRadius: 4,
                              ),
                            ],
                          ),
                          child: FilledButton(
                            onPressed: canRecord ? _recordAndAnalyze : null,
                            style: FilledButton.styleFrom(
                              backgroundColor: Colors.transparent,
                              foregroundColor: Colors.white,
                              minimumSize: Size.zero,
                              padding: EdgeInsets.zero,
                              shape: const CircleBorder(),
                            ),
                            child: Icon(
                              _busy ? Icons.graphic_eq : Icons.mic_rounded,
                              size: 42,
                            ),
                          ),
                        ),
                        const SizedBox(height: 10),
                        Text(
                          _secondsRemaining == null
                              ? _busy
                                    ? _text(
                                        'جارٍ معالجة العينة...',
                                        'Processing sample...',
                                      )
                                    : _text(
                                        'تسجيل عينة لمدة 10 ثوانٍ',
                                        'Record a 10-second sample',
                                      )
                              : _text(
                                  'جارٍ التسجيل: $_secondsRemaining ث',
                                  'Recording: $_secondsRemaining s',
                                ),
                          style: Theme.of(context).textTheme.labelLarge
                              ?.copyWith(
                                color: Colors.white,
                                fontWeight: FontWeight.w700,
                              ),
                          textAlign: TextAlign.center,
                        ),
                        const SizedBox(height: 8),
                        FittedBox(
                          fit: BoxFit.scaleDown,
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(
                                Icons.lock_outline,
                                size: 14,
                                color: Colors.white.withValues(alpha: 0.72),
                              ),
                              const SizedBox(width: 6),
                              Text(
                                _text(
                                  'يُحذف التسجيل أو الملف المؤقت بعد استخراج الخصائص ولا يُحتفظ بالصوت.',
                                  'Recordings and temporary copies are deleted after feature extraction; audio is not retained.',
                                ),
                                maxLines: 1,
                                style: Theme.of(context).textTheme.bodySmall
                                    ?.copyWith(
                                      color: Colors.white.withValues(
                                        alpha: 0.72,
                                      ),
                                    ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 16),
                  SizedBox(
                    width: double.infinity,
                    child: OutlinedButton.icon(
                      onPressed: widget.featureExtractor == null || _busy
                          ? null
                          : _pickAudioAndAnalyze,
                      style: OutlinedButton.styleFrom(
                        foregroundColor: Colors.white,
                        side: BorderSide(
                          color: Colors.white.withValues(alpha: 0.45),
                        ),
                        minimumSize: const Size.fromHeight(46),
                      ),
                      icon: const Icon(Icons.audio_file_outlined),
                      label: Text(
                        _text('اختيار تسجيل صوتي محفوظ', 'Choose saved audio'),
                      ),
                    ),
                  ),
                  if (_busy) ...[
                    const SizedBox(height: 14),
                    const LinearProgressIndicator(),
                  ],
                  if (_secondsRemaining != null) ...[
                    const SizedBox(height: 12),
                    Center(
                      child: OutlinedButton.icon(
                        onPressed: _stoppingRecording ? null : _stopRecording,
                        style: OutlinedButton.styleFrom(
                          foregroundColor: Colors.white,
                          side: BorderSide(
                            color: Colors.white.withValues(alpha: 0.65),
                          ),
                          minimumSize: const Size(0, 42),
                          padding: const EdgeInsets.symmetric(horizontal: 18),
                        ),
                        icon: const Icon(Icons.stop_circle_outlined),
                        label: Text(
                          _stoppingRecording
                              ? _text('جارٍ الإيقاف...', 'Stopping...')
                              : _text('إلغاء المعاينة', 'Cancel preview'),
                        ),
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _recordingStatusCard(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  Icons.shield_outlined,
                  color: colorScheme.primary,
                  size: 22,
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    _text('حالة التسجيل', 'Recording status'),
                    style: Theme.of(context).textTheme.titleMedium
                        ?.copyWith(fontWeight: FontWeight.w700),
                  ),
                ),
                IconButton(
                  onPressed: () => setState(() => _showRecordingStatus = false),
                  tooltip: _text(
                    'حذف توضيح حالة التسجيل',
                    'Dismiss recording status',
                  ),
                  icon: const Icon(Icons.close, size: 22),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              _text(
                'تم تسجيل عينة مؤقتة للمعالجة. يُحذف ملف الصوت تلقائيًا بعد استخراج الخصائص؛ هذا القسم يعرض توضيحًا فقط ولا يحتفظ بالصوت. يبقى ظاهرًا حتى تحذفه أو تغلق التطبيق.',
                'A temporary sample was recorded for processing. The audio file is automatically deleted after feature extraction; this section is informational only and does not keep the audio. It remains visible until dismissed or the app is closed.',
              ),
              style: Theme.of(context).textTheme.bodyMedium
                  ?.copyWith(color: colorScheme.onSurfaceVariant),
            ),
          ],
        ),
      ),
    );
  }

  Widget _resultCard(BuildContext context, AnalysisResult result) {
    final colorScheme = Theme.of(context).colorScheme;
    final percent = (result.score * 100).round();

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              _text('مؤشر الإشارة اليوم', 'Today’s signal indicator'),
              style: Theme.of(context).textTheme.titleLarge
                  ?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 12),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  '$percent%',
                  style: Theme.of(context).textTheme.headlineMedium?.copyWith(
                    color: colorScheme.primary,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 6,
                  ),
                  decoration: BoxDecoration(
                    color: colorScheme.secondaryContainer,
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text(
                    result.band,
                    style: Theme.of(context).textTheme.labelLarge
                        ?.copyWith(color: colorScheme.onSecondaryContainer),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            LinearProgressIndicator(value: result.score),
            if (result.simulated) ...[
              const SizedBox(height: 14),
              _notice(
                context,
                _text(
                  'نتيجة محاكاة وليست ناتجة عن نموذج مدرّب.',
                  'Simulated result; it was not produced by a trained model.',
                ),
                Colors.deepOrange,
                Icons.warning_amber_rounded,
              ),
            ],
            const SizedBox(height: 14),
            Text(
              result.summaryAr,
              style: Theme.of(context).textTheme.bodyLarge,
            ),
            ...result.detailsAr.map(
              (detail) => Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('• ', style: TextStyle(color: colorScheme.primary)),
                    Expanded(child: Text(detail)),
                  ],
                ),
              ),
            ),
            if (result.nextStepsAr.isNotEmpty) ...[
              const SizedBox(height: 16),
              Text(
                _text('خطوات عامة', 'General next steps'),
                style: Theme.of(context).textTheme.titleMedium
                    ?.copyWith(fontWeight: FontWeight.w700),
              ),
              ...result.nextStepsAr.map(
                (step) => Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('• ', style: TextStyle(color: colorScheme.primary)),
                      Expanded(child: Text(step)),
                    ],
                  ),
                ),
              ),
            ],
            const SizedBox(height: 14),
            Text(
              result.disclaimerAr,
              style: Theme.of(context).textTheme.bodySmall
                  ?.copyWith(color: colorScheme.onSurfaceVariant),
            ),
          ],
        ),
      ),
    );
  }

  Widget _notice(
    BuildContext context,
    String text,
    Color color,
    IconData icon,
  ) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.1),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: color.withValues(alpha: 0.3)),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.16),
            blurRadius: 18,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: color, size: 22),
          const SizedBox(width: 10),
          Expanded(
            child: Text(text, style: TextStyle(color: color, height: 1.4)),
          ),
        ],
      ),
    );
  }
}
