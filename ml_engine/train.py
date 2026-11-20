"""Train a lightweight baseline classifier from a labeled CSV dataset."""
import argparse
from pathlib import Path
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import classification_report, accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
try:
    from .feature_contract import feature_names
except ImportError:
    from feature_contract import feature_names

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, help="CSV with feature columns and label")
    parser.add_argument("--output", default="models/model.joblib")
    args = parser.parse_args()

    data = pd.read_csv(args.data)
    columns = feature_names()
    missing = [c for c in columns + ["label"] if c not in data.columns]
    if missing:
        raise SystemExit(f"Missing CSV columns: {', '.join(missing)}")
    data = data.dropna(subset=["label"])
    if data["label"].nunique() < 2:
        raise SystemExit("Training requires at least two distinct label classes.")
    counts = data["label"].value_counts()
    if counts.min() < 2:
        raise SystemExit("Each class needs at least two rows for stratified evaluation.")

    X, y = data[columns], data["label"].astype(str)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("classifier", RandomForestClassifier(
            n_estimators=250, class_weight="balanced", random_state=42
        )),
    ])
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)
    print(f"Test accuracy: {accuracy_score(y_test, predictions):.4f}")
    print(classification_report(y_test, predictions, zero_division=0))

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "feature_names": columns}, output)
    print(f"Saved model to: {output}")

if __name__ == "__main__":
    main()
