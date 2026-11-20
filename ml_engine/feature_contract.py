"""Validation and feature-vector conversion for audio_pipeline payloads."""
from typing import Any, Dict, List
import numpy as np

SCALAR_FEATURES = [
    "jitter_local", "shimmer_local", "f0_mean", "f0_std", "hnr_mean"
]
N_MFCC = 13

def validate_payload(payload: Dict[str, Any]) -> None:
    if payload.get("sample_rate") != 16000:
        raise ValueError("sample_rate must be 16000")
    if payload.get("channels") != 1:
        raise ValueError("channels must be 1")
    features = payload.get("features")
    if not isinstance(features, dict):
        raise ValueError("payload.features must be an object")
    for key in ("mfccs_mean", "mfccs_std"):
        values = features.get(key)
        if not isinstance(values, list) or len(values) != N_MFCC:
            raise ValueError(f"features.{key} must contain exactly 13 values")
    for key in SCALAR_FEATURES:
        if key not in features or not isinstance(features[key], (int, float)):
            raise ValueError(f"features.{key} must be numeric")

def feature_names() -> List[str]:
    return (
        [f"mfccs_mean_{i}" for i in range(N_MFCC)]
        + [f"mfccs_std_{i}" for i in range(N_MFCC)]
        + SCALAR_FEATURES
    )

def payload_to_vector(payload: Dict[str, Any]) -> np.ndarray:
    validate_payload(payload)
    f = payload["features"]
    values = list(f["mfccs_mean"]) + list(f["mfccs_std"])
    values += [f[k] for k in SCALAR_FEATURES]
    vector = np.asarray(values, dtype=float)
    if not np.isfinite(vector).all():
        raise ValueError("Feature vector contains NaN or infinite values")
    return vector.reshape(1, -1)
