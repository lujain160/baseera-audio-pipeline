import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from backend_api.config import Settings
from backend_api.main import create_app
from integration import extract_for_ml, payload_to_backend_features

SAMPLE_PATH = Path(__file__).parents[1] / "samples" / "synthetic_features.json"


def _sample():
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def test_audio_contract_maps_units_and_context_to_backend():
    mapped = payload_to_backend_features(
        _sample(),
        context_tag="after_exercise",
        user_id="demo_user_01",
        audio_deleted_locally=True,
    )

    assert mapped["jitter_local_pct"] == 1.12
    assert mapped["shimmer_local_pct"] == 3.45
    assert mapped["context_tag"] == "after_exercise"
    assert mapped["audio_deleted_locally"] is True
    assert mapped["user_id"] == "demo_user_01"
    assert "audio" not in mapped


def test_demo_analyze_then_download_pdf():
    features = payload_to_backend_features(
        _sample(),
        audio_deleted_locally=True,
    )
    client = TestClient(create_app(Settings(enable_demo_analyzer=True)))

    analysis_response = client.post("/analyze-features", json=features)
    assert analysis_response.status_code == 200
    result = analysis_response.json()
    assert result["model"]["simulated"] is True
    assert result["is_medical_diagnosis"] is False

    report_response = client.post(
        "/report/pdf",
        json={"analysis_id": result["analysis_id"]},
    )
    assert report_response.status_code == 200
    assert report_response.headers["content-type"] == "application/pdf"
    assert report_response.content.startswith(b"%PDF")


def test_invalid_recording_context_is_rejected():
    features = payload_to_backend_features(_sample())
    features["context_tag"] = "diagnosed_condition"
    client = TestClient(create_app(Settings(enable_demo_analyzer=True)))

    response = client.post("/analyze-features", json=features)

    assert response.status_code == 422


def test_default_audio_flow_refuses_to_continue_if_deletion_failed():
    sample = _sample()
    sample["privacy"]["raw_audio_deleted"] = False

    with patch("integration.extract_features", return_value=sample) as extract:
        with pytest.raises(RuntimeError, match="could not be deleted"):
            extract_for_ml("temporary.wav")

    extract.assert_called_once_with(
        "temporary.wav",
        delete_source=True,
        as_json=False,
    )


def test_personally_identifying_user_id_is_rejected():
    features = payload_to_backend_features(_sample())
    features["user_id"] = "person@example.com"
    client = TestClient(create_app(Settings(enable_demo_analyzer=True)))

    response = client.post("/analyze-features", json=features)

    assert response.status_code == 422
