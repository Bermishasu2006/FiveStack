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
import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from ai_engine.config import DATASET_PATH, DEPARTMENTS, MODEL_PATH
from ai_engine.classifier import predict_department
from ai_engine.engine import CivicPulseAI
from ai_engine.preprocessing import clean_text

EXPECTED_SHA256 = "0e24e42ae277a904573efd54fb96af901d883017698f2088d90ce7f80da33dc7"
OUTPUT_PATH = Path(__file__).resolve().parent / "reports" / "heldout_test_metrics.json"
THRESHOLD = 0.65


def confidence_diagnostics(model, engine, rows):
    texts = [clean_text(row["title"], row["description"]) for row in rows]
    labels = model.predict(texts)
    probabilities = model.predict_proba(texts)
    confidence = probabilities.max(axis=1)
    ordered = np.sort(probabilities, axis=1)
    margins = ordered[:, -1] - ordered[:, -2]
    direct_results = [predict_department(model, row["title"], row["description"]) for row in rows]
    engine_results = [engine.classify(row["title"], row["description"]) for row in rows]
    mismatch_count = 0
    for predicted, top, direct, production in zip(labels, confidence, direct_results, engine_results):
        if (
            predicted != direct["predicted_department"]
            or predicted != production["predicted_department"]
            or not np.isclose(top, direct["confidence"], rtol=0, atol=1e-12)
            or not np.isclose(top, production["confidence"], rtol=0, atol=1e-12)
            or direct["requires_review"] != production["requires_review"]
        ):
            mismatch_count += 1
    automatic = np.array([not item["requires_review"] for item in engine_results])
    y_true = [row["department"] for row in rows]
    bins = [0.0, 0.2, 0.3, 0.4, 0.5, 0.6, THRESHOLD, 1.0000001]
    bin_labels = ("0.00-0.20", "0.20-0.30", "0.30-0.40", "0.40-0.50",
                  "0.50-0.60", "0.60-0.65", "0.65-1.00")
    distribution = dict(zip(bin_labels, map(int, np.histogram(confidence, bins=bins)[0])))
    return {
        "records": len(rows),
        "minimum_top_confidence": float(confidence.min()),
        "maximum_top_confidence": float(confidence.max()),
        "mean_top_confidence": float(confidence.mean()),
        "median_top_confidence": float(np.median(confidence)),
        "confidence_percentiles": {
            str(percentile): float(np.percentile(confidence, percentile))
            for percentile in (5, 10, 25, 50, 75, 90, 95, 99)
        },
        "confidence_distribution": distribution,
        "at_or_above_0_65": int((confidence >= THRESHOLD).sum()),
        "requiring_human_review": int((~automatic).sum()),
        "automatic_routing_count": int(automatic.sum()),
        "automatic_routing_coverage": float(automatic.mean()),
        "automatic_routing_accuracy": float(accuracy_score(
            [truth for truth, take in zip(y_true, automatic) if take],
            [pred for pred, take in zip(labels, automatic) if take],
        )) if automatic.any() else None,
        "production_vs_direct_prediction_mismatches": mismatch_count,
    }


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
    train = [row for row in rows if row["scenario_group"] in train_groups]
    validation = [row for row in rows if row["scenario_group"] in validation_groups]
    test = [row for row in rows if row["scenario_group"] in test_groups]
    if test_groups & validation_groups or test_groups & train_groups or validation_groups & train_groups:
        raise RuntimeError("Scenario group overlap found in held-out split.")
    artifact = joblib.load(MODEL_PATH)
    model = artifact.get("model") if isinstance(artifact, dict) else artifact
    engine = CivicPulseAI()
    if engine.model is None or engine.load_error is not None:
        raise RuntimeError("Production engine could not load the verified model.")
    x = [clean_text(row["title"], row["description"]) for row in test]
    y_true = [row["department"] for row in test]
    y_pred = model.predict(x)
    probabilities = model.predict_proba(x)
    confidence = probabilities.max(axis=1)
    automatic = np.array([not engine.classify(row["title"], row["description"])["requires_review"] for row in test])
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
        "confidence_threshold_analysis": {
            "validation": confidence_diagnostics(model, engine, validation),
            "held_out_test": confidence_diagnostics(model, engine, test),
        },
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
