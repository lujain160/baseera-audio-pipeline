import 'package:material_ui/material_ui.dart';

import 'screens/home_screen.dart';
import 'services/api_service.dart';
import 'services/audio_capture_service.dart';
import 'services/feature_extractor.dart';

const demoMode = bool.fromEnvironment('DEMO_MODE', defaultValue: false);
const apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://10.0.2.2:8000',
);

void main() {
  runApp(
    BasiraApp(
      demoMode: demoMode,
      apiService: ApiService(baseUrl: apiBaseUrl),
      audioCaptureService: DeviceAudioCaptureService(),
      featureExtractor: demoMode ? SyntheticDemoFeatureExtractor() : null,
    ),
  );
}

class BasiraApp extends StatefulWidget {
  const BasiraApp({
    required this.demoMode,
    required this.apiService,
    required this.audioCaptureService,
    required this.featureExtractor,
    super.key,
  });

  final bool demoMode;
  final ApiService apiService;
  final AudioCaptureService audioCaptureService;
  final AudioFeatureExtractor? featureExtractor;

  @override
  State<BasiraApp> createState() => _BasiraAppState();
}

class _BasiraAppState extends State<BasiraApp> {
  bool _isDarkMode = false;
  Color _seedColor = const Color(0xff607d8b);

  ThemeData _buildTheme(Brightness brightness) {
    final scheme = ColorScheme.fromSeed(
      seedColor: _seedColor,
      brightness: brightness,
    );
    final buttonShape = RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(16),
    );

    return ThemeData(
      colorScheme: scheme,
      useMaterial3: true,
      scaffoldBackgroundColor: brightness == Brightness.light
          ? const Color(0xff07172d)
          : scheme.surface,
      visualDensity: VisualDensity.standard,
      textTheme: ThemeData(brightness: brightness).textTheme
          .apply(bodyColor: scheme.onSurface, displayColor: scheme.onSurface),
      appBarTheme: AppBarTheme(
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        backgroundColor: scheme.surface.withValues(alpha: 0.94),
        foregroundColor: scheme.onSurface,
        surfaceTintColor: Colors.transparent,
        toolbarHeight: 76,
        titleSpacing: 16,
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(bottom: Radius.circular(24)),
        ),
      ),
      cardTheme: CardThemeData(
        color: scheme.surface,
        surfaceTintColor: Colors.transparent,
        elevation: 12,
        shadowColor: scheme.shadow.withValues(alpha: 0.24),
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(22),
          side: BorderSide(
            color: scheme.outlineVariant.withValues(alpha: 0.55),
          ),
        ),
      ),
      iconTheme: IconThemeData(color: scheme.onSurfaceVariant, size: 24),
      dividerTheme: DividerThemeData(
        color: scheme.outlineVariant,
        thickness: 1,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: scheme.surfaceContainerHighest.withValues(alpha: 0.55),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: scheme.outlineVariant),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: scheme.outlineVariant),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: BorderSide(color: scheme.primary, width: 2),
        ),
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 16,
          vertical: 14,
        ),
      ),
      progressIndicatorTheme: ProgressIndicatorThemeData(
        linearTrackColor: scheme.surfaceContainerHighest,
        color: scheme.primary,
        linearMinHeight: 7,
      ),
      filledButtonTheme: FilledButtonThemeData(
        style:
            FilledButton.styleFrom(
              backgroundColor: scheme.primary,
              foregroundColor: scheme.onPrimary,
              minimumSize: const Size.fromHeight(48),
              shape: buttonShape,
            ).copyWith(
              elevation: WidgetStateProperty.resolveWith<double?>((states) {
                if (states.contains(WidgetState.disabled)) return 0;
                if (states.contains(WidgetState.pressed)) return 3;
                if (states.contains(WidgetState.hovered)) return 8;
                return 1;
              }),
              shadowColor: WidgetStatePropertyAll(scheme.shadow),
            ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: scheme.primary,
          side: BorderSide(color: scheme.primary, width: 1.5),
          minimumSize: const Size.fromHeight(48),
          shape: buttonShape,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'بصيرة | Basira',
      theme: _buildTheme(Brightness.light),
      darkTheme: _buildTheme(Brightness.dark),
      themeMode: _isDarkMode ? ThemeMode.dark : ThemeMode.light,
      home: HomeScreen(
        demoMode: widget.demoMode,
        apiService: widget.apiService,
        audioCaptureService: widget.audioCaptureService,
        featureExtractor: widget.featureExtractor,
        isDarkMode: _isDarkMode,
        seedColor: _seedColor,
        onToggleTheme: () => setState(() => _isDarkMode = !_isDarkMode),
        onColorSelected: (color) => setState(() => _seedColor = color),
      ),
    );
  }
}
