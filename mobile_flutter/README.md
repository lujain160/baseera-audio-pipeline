# Basira Flutter app

Flutter client for Android and iOS. The interface supports Arabic and English,
recording context selection, a local 10-second recording, API analysis, and PDF
sharing.

## Run a clearly marked demo

Start the backend from the project root in one terminal:

```bash
cd backend_api
ENABLE_DEMO_ANALYZER=true python -m uvicorn backend_api.main:app --host 0.0.0.0 --port 8000
```

In another terminal:

```bash
cd mobile_flutter
flutter pub get
flutter test
flutter run --dart-define=DEMO_MODE=true
```

Android Emulator uses `http://10.0.2.2:8000` by default. For iOS Simulator,
pass `--dart-define=API_BASE_URL=http://127.0.0.1:8000`. For a physical device,
use the computer's reachable LAN address.

Demo mode records to an application temporary directory, deletes that file
before any network request, and submits fixed synthetic features. The voice
recording is not analyzed. The backend must also be in demo mode and marks its
response as simulated.

## Production integration status

The production capture/analyze button is disabled by default because there is
not yet a tested on-device DSP implementation. Implement `AudioFeatureExtractor`
in `lib/services/feature_extractor.dart` and inject it from `main.dart` before
enabling production analysis. The extractor processes the local file only; the
screen deletes it before making any API request. `ApiService` accepts feature
JSON only; it has no audio upload method.

The API host can be overridden with `API_BASE_URL`. API request/response models
are in `lib/models/analysis_models.dart`; recording, networking, and report
sharing have separate service interfaces.

## Interface options and recording status

The app bar lets users switch between light and dark mode and choose the
interface accent color from a palette of ten options. The selected color applies
to both themes for the current app session; restarting the app restores the
default color. The long recording button gains a shadow when hovered on
platforms with a mouse pointer.

After a recording completes, a status card explains that the audio file is
temporary and is deleted after feature extraction. The card contains no audio
and remains visible until dismissed or the app is closed. It does not keep the
recording or persist between launches.

Run checks with:

```bash
flutter analyze
flutter test
```

All displayed output is exploratory and non-diagnostic. No personal identifier
or raw audio is sent to the backend. Demo mode uses the fixed opaque ID
`demo_user_01`, which is not forwarded to the external model.
