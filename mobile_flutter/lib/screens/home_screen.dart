import 'package:material_ui/material_ui.dart';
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
  bool _showRecordingStatus = false;
  int? _secondsRemaining;
  String? _error;

  String _text(String ar, String en) => _isArabic ? ar : en;

  Future<void> _showColorPicker() async {
    await showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(_text('اختر لون الواجهة', 'Choose interface color')),
        content: Wrap(
          spacing: 8,
          runSpacing: 8,
          children: _themeColors.map((choice) {
            final isSelected = choice.color == widget.seedColor;
            final checkColor = choice.color.computeLuminance() > 0.5
                ? Colors.black
                : Colors.white;
            return IconButton(
              tooltip: _text(choice.nameAr, choice.nameEn),
              onPressed: () {
                widget.onColorSelected(choice.color);
                Navigator.of(dialogContext).pop();
              },
              icon: Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  color: choice.color,
                  shape: BoxShape.circle,
                  border: Border.all(
                    color: isSelected
                        ? Theme.of(dialogContext).colorScheme.onSurface
                        : Colors.transparent,
                    width: 2,
                  ),
                ),
                child: isSelected
                    ? Icon(Icons.check, color: checkColor, size: 20)
                    : null,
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
          if (mounted) setState(() => _secondsRemaining = remaining);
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
    final result = _result;
    return Scaffold(
      appBar: AppBar(
        title: const Text('بصيرة | Basira'),
        actions: [
          IconButton(
            onPressed: _showColorPicker,
            tooltip: _text('اختيار لون الواجهة', 'Choose interface color'),
            icon: const Icon(Icons.palette_outlined),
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
            ),
          ),
          TextButton(
            onPressed: () => setState(() => _isArabic = !_isArabic),
            child: Text(_isArabic ? 'English' : 'العربية'),
          ),
        ],
      ),
      body: Directionality(
        textDirection: _isArabic ? TextDirection.rtl : TextDirection.ltr,
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            if (widget.demoMode)
              _notice(
                context,
                _text(
                  'وضع عرض تجريبي: التسجيل يُحذف ولا يُحلّل. تُرسل خصائص اصطناعية فقط، وقد يعيد الخادم نتيجة محاكاة.',
                  'Demo mode: the recording is deleted, not analyzed. Only synthetic features are sent; the server may return a simulated result.',
                ),
                Colors.deepOrange,
              )
            else
              _notice(
                context,
                _text(
                  'استخراج الخصائص الصوتية محليًا غير مهيأ بعد. لن يُرسل التطبيق تسجيلًا أو نتيجة بديلة.',
                  'On-device audio feature extraction is not configured. The app will not upload audio or substitute a result.',
                ),
                Theme.of(context).colorScheme.primary,
              ),
            if (_showRecordingStatus) ...[
              const SizedBox(height: 16),
              _recordingStatusCard(context),
            ],
            const SizedBox(height: 16),
            Text(
              _text('سياق التسجيل', 'Recording context'),
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 8),
            DropdownButtonFormField<RecordingContext>(
              initialValue: _context,
              decoration: const InputDecoration(border: OutlineInputBorder()),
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
            const SizedBox(height: 16),
            FilledButton.icon(
              onPressed: widget.featureExtractor != null && !_busy
                  ? _recordAndAnalyze
                  : null,
              icon: Icon(_busy ? Icons.mic : Icons.mic_none),
              label: Text(
                _secondsRemaining == null
                    ? _text(
                        'تسجيل عينة لمدة 10 ثوانٍ',
                        'Record a 10-second sample',
                      )
                    : _text(
                        'جارٍ التسجيل: $_secondsRemaining ث',
                        'Recording: $_secondsRemaining s',
                      ),
              ),
            ),
            if (_busy) ...[
              const SizedBox(height: 12),
              const LinearProgressIndicator(),
            ],
            if (_error != null) ...[
              const SizedBox(height: 16),
              _notice(context, _error!, Theme.of(context).colorScheme.error),
            ],
            if (result != null) ...[
              const SizedBox(height: 24),
              _resultCard(context, result),
              const SizedBox(height: 12),
              OutlinedButton.icon(
                onPressed: _busy ? null : _shareReport,
                icon: const Icon(Icons.share),
                label: Text(_text('مشاركة تقرير PDF', 'Share PDF report')),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _recordingStatusCard(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    _text('حالة التسجيل', 'Recording status'),
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
                IconButton(
                  onPressed: () => setState(() => _showRecordingStatus = false),
                  tooltip: _text(
                    'حذف توضيح حالة التسجيل',
                    'Dismiss recording status',
                  ),
                  icon: const Icon(Icons.delete_outline),
                ),
              ],
            ),
            Text(
              _text(
                'تم تسجيل عينة مؤقتة للمعالجة. يُحذف ملف الصوت تلقائيًا بعد استخراج الخصائص؛ هذا القسم يعرض توضيحًا فقط ولا يحتفظ بالصوت. يبقى ظاهرًا حتى تحذفه أو تغلق التطبيق.',
                'A temporary sample was recorded for processing. The audio file is automatically deleted after feature extraction; this section is informational only and does not keep the audio. It remains visible until dismissed or the app is closed.',
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _resultCard(BuildContext context, AnalysisResult result) {
    final percent = (result.score * 100).round();
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              _text('مؤشر الإشارة اليوم', 'Today’s signal indicator'),
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 8),
            Text('$percent% · ${result.band}'),
            const SizedBox(height: 8),
            LinearProgressIndicator(value: result.score),
            if (result.simulated) ...[
              const SizedBox(height: 12),
              _notice(
                context,
                _text(
                  'نتيجة محاكاة وليست ناتجة عن نموذج مدرّب.',
                  'Simulated result; it was not produced by a trained model.',
                ),
                Colors.deepOrange,
              ),
            ],
            const SizedBox(height: 12),
            Text(result.summaryAr),
            ...result.detailsAr.map(
              (detail) => Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Text('• $detail'),
              ),
            ),
            if (result.nextStepsAr.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(
                _text('خطوات عامة', 'General next steps'),
                style: Theme.of(context).textTheme.titleMedium,
              ),
              ...result.nextStepsAr.map(
                (step) => Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Text('• $step'),
                ),
              ),
            ],
            const SizedBox(height: 12),
            Text(
              result.disclaimerAr,
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }

  Widget _notice(BuildContext context, String text, Color color) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.1),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Text(text, style: TextStyle(color: color)),
    );
  }
}
