import pytest
try:
    from ml_engine.feature_contract import validate_payload, payload_to_vector
except ImportError:
    from feature_contract import validate_payload, payload_to_vector

def sample_payload():
    return {
        "sample_rate": 16000,
        "channels": 1,
        "duration_sec": 2.0,
        "features": {
            "mfccs_mean": [0.0] * 13,
            "mfccs_std": [1.0] * 13,
            "jitter_local": 0.01,
            "shimmer_local": 0.02,
            "f0_mean": 120.0,
            "f0_std": 5.0,
            "hnr_mean": 15.0
        },
        "privacy": {"raw_audio_deleted": True, "processed_locally": True}
    }

def test_valid_payload_has_31_features():
    payload = sample_payload()
    validate_payload(payload)
    assert payload_to_vector(payload).shape == (1, 31)

def test_rejects_wrong_sample_rate():
    payload = sample_payload()
    payload["sample_rate"] = 44100
    with pytest.raises(ValueError):
        validate_payload(payload)

def test_rejects_wrong_mfcc_length():
    payload = sample_payload()
    payload["features"]["mfccs_mean"] = [0.0] * 12
    with pytest.raises(ValueError):
        validate_payload(payload)
