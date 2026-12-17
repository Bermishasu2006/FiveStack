import random
import joblib
import pandas as pd
import sklearn

from datetime import datetime, timezone

from ai_engine.config import (
    DATASET_PATH,
    MODEL_PATH,
    MODEL_DIR,
    DEPARTMENTS,
    RANDOM_SEED,
    CONFIDENCE_THRESHOLD,
    MIN_PROBABILITY_MARGIN,
)
from ai_engine.classifier import create_classifier
from ai_engine.preprocessing import clean_text


def split_by_scenario_group(df):
    """
    Split by complete scenario groups, never individual rows.

    Per department:
    12 groups for training
    3 groups for validation
    3 groups for testing

    18 groups total per department.
    """

    rng = random.Random(RANDOM_SEED)

    train_indices = []
    validation_indices = []
    test_indices = []

    for department in DEPARTMENTS:
        department_df = df[df["department"] == department]

        groups = department_df["scenario_group"].unique().tolist()

        if len(groups) != 18:
            raise ValueError(
                f"{department} has {len(groups)} groups. "
                "Expected exactly 18 scenario groups."
            )

        rng.shuffle(groups)

        train_groups = groups[:12]
        validation_groups = groups[12:15]
        test_groups = groups[15:18]

        train_indices.extend(
            department_df[
                department_df["scenario_group"].isin(train_groups)
            ].index.tolist()
        )

        validation_indices.extend(
            department_df[
                department_df["scenario_group"].isin(validation_groups)
            ].index.tolist()
        )

        test_indices.extend(
            department_df[
                department_df["scenario_group"].isin(test_groups)
            ].index.tolist()
        )

    train_df = df.loc[train_indices].copy()
    validation_df = df.loc[validation_indices].copy()
    test_df = df.loc[test_indices].copy()

    return train_df, validation_df, test_df


def main():
    print("CivicPulse AI model training started...\n")

    if not DATASET_PATH.exists():
        raise FileNotFoundError("Dataset not found. Generate it first.")

    df = pd.read_csv(DATASET_PATH)

    required_columns = {"title", "description", "department", "scenario_group"}

    if not required_columns.issubset(df.columns):
        raise ValueError("Dataset is missing required columns.")

    # Split using scenario groups
    train_df, validation_df, test_df = split_by_scenario_group(df)

    print(f"Training records: {len(train_df)}")
    print(f"Validation records: {len(validation_df)}")
    print(f"Test records: {len(test_df)}")

    # Check group leakage
    train_groups = set(train_df["scenario_group"])
    validation_groups = set(validation_df["scenario_group"])
    test_groups = set(test_df["scenario_group"])

    assert train_groups.isdisjoint(validation_groups)
    assert train_groups.isdisjoint(test_groups)
    assert validation_groups.isdisjoint(test_groups)

    print("\nScenario group leakage check: PASSED")

    # Check all departments are represented in every split
    for split_name, split_df in [
        ("Training", train_df),
        ("Validation", validation_df),
        ("Test", test_df),
    ]:
        missing = set(DEPARTMENTS) - set(split_df["department"].unique())

        if missing:
            raise ValueError(f"{split_name} split is missing departments: {missing}")

    # Preprocess training text
    X_train = [
        clean_text(title, description)
        for title, description in zip(train_df["title"], train_df["description"])
    ]

    y_train = train_df["department"].tolist()

    # Train only on training data
    model = create_classifier()
    model.fit(X_train, y_train)

    # Evaluate validation data for development
    X_validation = [
        clean_text(title, description)
        for title, description in zip(
            validation_df["title"], validation_df["description"]
        )
    ]

    validation_predictions = model.predict(X_validation)

    validation_accuracy = float(
        (validation_predictions == validation_df["department"].to_numpy()).mean()
    )

    # Save trained model and metadata
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    metadata = {
        "model_type": "TF-IDF + Logistic Regression",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_records": int(len(df)),
        "training_records": int(len(train_df)),
        "validation_records": int(len(validation_df)),
        "test_records": int(len(test_df)),
        "departments": DEPARTMENTS,
        "random_seed": RANDOM_SEED,
        "scenario_groups_per_department": 18,
        "validation_accuracy": validation_accuracy,
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "minimum_probability_margin": MIN_PROBABILITY_MARGIN,
        "sklearn_version": sklearn.__version__,
        "evaluation_status": ("Validation evaluated. Independent test pending."),
    }

    artifact = {"model": model, "metadata": metadata}

    joblib.dump(artifact, MODEL_PATH)

    print("\nModel training completed!")
    print(f"Validation accuracy: {validation_accuracy:.4f}")
    print(f"Model saved to: {MODEL_PATH}")
    print("\nIndependent test data has NOT been used for tuning.")


if __name__ == "__main__":
    main()
