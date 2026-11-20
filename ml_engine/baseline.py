"""Create and compare a user's statistical acoustic baseline."""
import argparse
import json
from pathlib import Path
import numpy as np
try:
    from .feature_contract import validate_payload, SCALAR_FEATURES, N_MFCC
except ImportError:
    from feature_contract import validate_payload, SCALAR_FEATURES, N_MFCC

FEATURE_KEYS = (
    [f"mfccs_mean_{i}" for i in range(N_MFCC)]
    + [f"mfccs_std_{i}" for i in range(N_MFCC)]
    + SCALAR_FEATURES
)

def flatten(payload):
    validate_payload(payload)
    f = payload["features"]
    vals = list(f["mfccs_mean"]) + list(f["mfccs_std"])
    vals += [f[k] for k in SCALAR_FEATURES]
    arr = np.asarray(vals, dtype=float)
    if not np.isfinite(arr).all():
        raise ValueError("Features contain NaN or infinite values")
    return arr

def create_baseline(payloads):
    if not payloads:
        raise ValueError("At least one feature payload is required")
    matrix = np.vstack([flatten(p) for p in payloads])
    return {
        "feature_names": FEATURE_KEYS,
        "mean": matrix.mean(axis=0).tolist(),
        "std": matrix.std(axis=0, ddof=0).tolist(),
        "sample_count": int(matrix.shape[0]),
        "method": "per-user mean and standard deviation; exploratory only"
    }

def compare_to_baseline(payload, baseline):
    vector = flatten(payload)
    mean = np.asarray(baseline["mean"], dtype=float)
    std = np.asarray(baseline["std"], dtype=float)
    safe_std = np.where(std < 1e-8, 1.0, std)
    z = np.abs((vector - mean) / safe_std)
    return {
        "mean_absolute_z_score": round(float(z.mean()), 4),
        "max_absolute_z_score": round(float(z.max()), 4),
        "feature_deviations": {
            name: round(float(score), 4)
            for name, score in zip(FEATURE_KEYS, z)
        },
        "notice": "مقارنة إحصائية استكشافية وليست حكماً طبياً."
    }

def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("create")
    c.add_argument("--input", required=True, help="JSON array of feature payloads")
    c.add_argument("--output", required=True)
    m = sub.add_parser("compare")
    m.add_argument("--input", required=True, help="One feature payload JSON")
    m.add_argument("--baseline", required=True)
    args = parser.parse_args()

    if args.command == "create":
        baseline = create_baseline(read_json(args.input))
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(baseline, f, ensure_ascii=False, indent=2)
        print(f"Baseline saved to {args.output}")
    else:
        result = compare_to_baseline(read_json(args.input), read_json(args.baseline))
        print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
