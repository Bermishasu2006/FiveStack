"""Evaluate the frozen, trusted model on the original grouped held-out split.

This script never fits or tunes the model and writes to heldout_test_metrics.json,
leaving the existing validation reports untouched.
"""
import csv
import hashlib
import json
import random
from pathlib import Path

import joblib
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from ai_engine.config import DATASET_PATH, DEPARTMENTS, MODEL_PATH
from ai_engine.preprocessing import clean_text

EXPECTED_SHA256 = "0e24e42ae277a904573efd54fb96af901d883017698f2088d90ce7f80da33dc7"
OUTPUT_PATH = Path(__file__).resolve().parent / "reports" / "heldout_test_metrics.json"


def main():
    digest = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise RuntimeError("Trusted model checksum mismatch; refusing to deserialize.")
    # Reproduce split_by_scenario_group without optional pandas installation.
    with DATASET_PATH.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    rng = random.Random(42)
    test_groups, validation_groups, train_groups = set(), set(), set()
    for department in DEPARTMENTS:
        groups = list(dict.fromkeys(row["scenario_group"] for row in rows if row["department"] == department))
        if len(groups) != 18:
            raise RuntimeError(f"Unexpected scenario count for {department}.")
        rng.shuffle(groups)
        train_groups.update(groups[:12])
        validation_groups.update(groups[12:15])
        test_groups.update(groups[15:18])
    test = [row for row in rows if row["scenario_group"] in test_groups]
    validation = [row for row in rows if row["scenario_group"] in validation_groups]
    if test_groups & validation_groups or test_groups & train_groups or validation_groups & train_groups:
        raise RuntimeError("Scenario group overlap found in held-out split.")
    artifact = joblib.load(MODEL_PATH)
    model = artifact.get("model") if isinstance(artifact, dict) else artifact
    x = [clean_text(row["title"], row["description"]) for row in test]
    y_true = [row["department"] for row in test]
    y_pred = model.predict(x)
    probabilities = model.predict_proba(x)
    confidence = probabilities.max(axis=1)
    automatic = confidence >= 0.65
    report = classification_report(y_true, y_pred, labels=DEPARTMENTS, output_dict=True, zero_division=0)
    metrics = {
        "evaluation_split": "held-out synthetic test groups; frozen model; no tuning",
        "model_sha256": digest,
        "dataset_records": len(rows),
        "training_records": sum(row["scenario_group"] in train_groups for row in rows),
        "validation_records": len(validation),
        "test_records": len(test),
        "scenario_groups_disjoint_from_validation": True,
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_precision": report["macro avg"]["precision"],
        "macro_recall": report["macro avg"]["recall"],
        "macro_f1": report["macro avg"]["f1-score"],
        "weighted_f1": report["weighted avg"]["f1-score"],
        "confidence_threshold": 0.65,
        "minimum_probability_margin": 0.15,
        "classification_report": report,
        "confusion_matrix_labels": DEPARTMENTS,
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=DEPARTMENTS).tolist(),
        "automatic_routing_coverage": float(automatic.mean()),
        "automatic_routing_accuracy": float(accuracy_score([y for y, take in zip(y_true, automatic) if take], [p for p, take in zip(y_pred, automatic) if take])) if automatic.any() else None,
        "human_review_rate": float((~automatic).mean()),
        "limitations": "Synthetic dataset only; routing coverage applies the 0.65 confidence threshold. The 0.15 margin rule is redundant for normalized probabilities at this cutoff. Not evidence of real-world accuracy or calibrated probabilities.",
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
