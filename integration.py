"""Bridge member 1 audio extraction to member 2 ML feature contract."""
import json
from pathlib import Path
from audio_pipeline.feature_extractor import extract_features
from ml_engine.feature_contract import payload_to_vector


def extract_for_ml(audio_path, *, delete_source=False):
    """Extract a standard payload and validate/convert it to the 31-value ML vector.

    Keep delete_source=False for original training files. For disposable inference
    recordings, explicitly pass delete_source=True to request raw-file deletion.
    """
    payload = extract_features(audio_path, delete_source=delete_source, as_json=False)
    vector = payload_to_vector(payload)
    return payload, vector


def save_payload(audio_path, output_json, *, delete_source=False):
    payload, vector = extract_for_ml(audio_path, delete_source=delete_source)
    Path(output_json).parent.mkdir(parents=True, exist_ok=True)
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return vector
