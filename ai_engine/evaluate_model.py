import json
import joblib
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    ConfusionMatrixDisplay,
)

from ai_engine.config import DATASET_PATH, MODEL_PATH, REPORT_DIR, DEPARTMENTS
from ai_engine.train_model import split_by_scenario_group
from ai_engine.preprocessing import clean_text


def main():
    print("CivicPulse AI validation evaluation started...\n")

    if not MODEL_PATH.exists():
        raise FileNotFoundError("Trained model not found.")

    artifact = joblib.load(MODEL_PATH)
    model = artifact["model"]

    df = pd.read_csv(DATASET_PATH)

    # Recreate exactly the same group-aware split.
    _, validation_df, _ = split_by_scenario_group(df)

    X_validation = [
        clean_text(title, description)
        for title, description in zip(
            validation_df["title"], validation_df["description"]
        )
    ]

    y_true = validation_df["department"].tolist()
    y_pred = model.predict(X_validation)

    print("\nMISCLASSIFIED COMPLAINTS:\n")

    for index, (actual, predicted) in enumerate(zip(y_true, y_pred)):
        if actual != predicted:
            row = validation_df.iloc[index]

            print("-" * 60)
            print("Actual department:   ", actual)
            print("Predicted department:", predicted)
            print("Title:               ", row["title"])
            print("Description:         ", row["description"])

    accuracy = accuracy_score(y_true, y_pred)

    report = classification_report(
        y_true, y_pred, labels=DEPARTMENTS, output_dict=True, zero_division=0
    )

    matrix = confusion_matrix(y_true, y_pred, labels=DEPARTMENTS)

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    # Save evaluation metrics.
    metrics = {
        "evaluation_split": "validation",
        "records": len(validation_df),
        "accuracy": float(accuracy),
        "macro_f1": float(report["macro avg"]["f1-score"]),
        "weighted_f1": float(report["weighted avg"]["f1-score"]),
        "classification_report": report,
    }

    metrics_path = REPORT_DIR / "evaluation_metrics.json"

    with open(metrics_path, "w", encoding="utf-8") as file:
        json.dump(metrics, file, indent=4)

    # Save readable classification report.
    report_text = classification_report(
        y_true, y_pred, labels=DEPARTMENTS, zero_division=0
    )

    report_path = REPORT_DIR / "classification_report.txt"
    report_path.write_text(report_text, encoding="utf-8")

    # Save confusion matrix image.
    display = ConfusionMatrixDisplay(
        confusion_matrix=matrix, display_labels=DEPARTMENTS
    )

    display.plot(xticks_rotation=45)
    plt.title("CivicPulse AI - Validation Confusion Matrix")
    plt.tight_layout()

    matrix_path = REPORT_DIR / "confusion_matrix.png"
    plt.savefig(matrix_path)
    plt.close()

    print(f"Validation accuracy: {accuracy:.4f}")
    print(f"Macro F1-score: {report['macro avg']['f1-score']:.4f}")
    print(f"Weighted F1-score: {report['weighted avg']['f1-score']:.4f}")

    print("\nDepartment-wise performance:\n")
    print(report_text)

    print(f"\nMetrics saved: {metrics_path}")
    print(f"Report saved: {report_path}")
    print(f"Confusion matrix saved: {matrix_path}")


if __name__ == "__main__":
    main()
