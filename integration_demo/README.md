# Integration demo

Runs the audio-feature contract through the API analysis and PDF-report routes
using an explicitly synthetic sample. The demo does not generate or upload raw
audio and does not require a trained model.

From the project root, install both the project and backend dependencies first:

```bash
python -m pip install -r requirements.txt -r backend_api/requirements.txt
```

Then run:

```bash
PYTHONPATH=backend_api python -m integration_demo.run_demo
PYTHONPATH=backend_api python -m pytest integration_demo/tests -q
```

The demo enables the backend's built-in heuristic analyzer only inside its
in-process test client. Every returned analysis is marked simulated; it is not
a clinical result and must not be used to assess health.

`integration.py` also exposes `payload_to_backend_features()`, which validates
the feature-extraction contract and maps Praat Jitter/Shimmer ratios to the
backend's percentage fields.
