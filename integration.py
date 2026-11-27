"""Bridge member 1 audio extraction to member 2 ML feature contract."""
import json
from pathlib import Path
from audio_pipeline.feature_extractor import extract_features
from ml_engine.feature_contract import payload_to_vector


def extract_for_ml(audio_path, *, delete_source=True):
    """Extract a standard payload and validate/convert it to the 31-value ML vector.

    Raw-file deletion is the default. Keep delete_source=False only for authorized
    training data that must be retained in a secure environment.
    """
    payload = extract_features(audio_path, delete_source=delete_source, as_json=False)
    if delete_source and not payload["privacy"]["raw_audio_deleted"]:
        raise RuntimeError("Raw audio could not be deleted; refusing to continue.")
    vector = payload_to_vector(payload)
    return payload, vector


def save_payload(audio_path, output_json, *, delete_source=True):
    payload, vector = extract_for_ml(audio_path, delete_source=delete_source)
    Path(output_json).parent.mkdir(parents=True, exist_ok=True)
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return vector


def payload_to_backend_features(
    payload,
    *,
    context_tag="normal",
    user_id=None,
    audio_deleted_locally=None,
):
    """Map the extractor contract to the backend API contract.

    Praat returns jitter and shimmer as ratios; the backend schema represents
    these measurements as percentages.
    """
    payload_to_vector(payload)
    if context_tag not in {"normal", "after_exercise", "temporary_cold"}:
        raise ValueError(f"Unsupported context_tag: {context_tag}")

    features = payload["features"]
    api_payload = {
        "duration_sec": payload["duration_sec"],
        "context_tag": context_tag,
        "f0_mean_hz": features["f0_mean"],
        "f0_std_hz": features["f0_std"],
        "jitter_local_pct": round(features["jitter_local"] * 100, 6),
        "shimmer_local_pct": round(features["shimmer_local"] * 100, 6),
        "hnr_db": features["hnr_mean"],
        "mfcc_mean": features["mfccs_mean"],
    }
    if audio_deleted_locally is not None:
        api_payload["audio_deleted_locally"] = audio_deleted_locally
    if user_id is not None:
        api_payload["user_id"] = user_id
    return api_payload
