"""Inference for one audio_pipeline JSON payload."""
import argparse
import json
import joblib
import numpy as np
try:
    from .feature_contract import payload_to_vector
except ImportError:
    from feature_contract import payload_to_vector

NOTICE = "نتيجة نموذج أولي وليست تشخيصاً طبياً."

def predict_payload(payload, model_bundle):
    vector = payload_to_vector(payload)
    model = model_bundle["model"]
    label = str(model.predict(vector)[0])
    probabilities = model.predict_proba(vector)[0]
    classes = [str(c) for c in model.classes_]
    confidence = float(np.max(probabilities))

    # Risk is defined only when a 'normal' class exists:
    # 1 - P(normal), not a medical probability.
    risk = None
    if "normal" in classes:
        risk = round((1.0 - float(probabilities[classes.index("normal")])) * 100, 2)

    return {
        "predicted_label": label,
        "risk_percentage": risk,
        "confidence": round(confidence, 4),
        "notice": NOTICE,
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--model", default="models/model.joblib")
    args = parser.parse_args()
    with open(args.input, encoding="utf-8") as f:
        payload = json.load(f)
    bundle = joblib.load(args.model)
    print(json.dumps(predict_payload(payload, bundle), ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
