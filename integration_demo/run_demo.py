"""Run a synthetic end-to-end demo without uploading or creating audio."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend_api.config import Settings
from backend_api.main import create_app
from integration import payload_to_backend_features

SAMPLE_PATH = Path(__file__).parent / "samples" / "synthetic_features.json"


def main() -> None:
    payload = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    api_features = payload_to_backend_features(
        payload,
        context_tag="normal",
        audio_deleted_locally=True,
    )
    with TestClient(create_app(Settings(enable_demo_analyzer=True))) as client:
        analysis_response = client.post("/analyze-features", json=api_features)
        analysis_response.raise_for_status()
        analysis = analysis_response.json()

        report_response = client.post(
            "/report/pdf",
            json={"analysis_id": analysis["analysis_id"]},
        )
        report_response.raise_for_status()
        if report_response.headers.get("content-type") != "application/pdf":
            raise RuntimeError("The report endpoint did not return a PDF.")

    print("Synthetic non-clinical integration demo completed.")
    print(f"Model simulated: {analysis['model']['simulated']}")
    print(f"Signal band: {analysis['signal']['band']}")
    print(f"Report bytes: {len(report_response.content)}")
    print("No raw audio was created or sent.")


if __name__ == "__main__":
    main()
