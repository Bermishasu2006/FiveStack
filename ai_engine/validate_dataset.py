import json
import pandas as pd

from ai_engine.config import DATASET_PATH, DEPARTMENTS, REPORT_DIR


def validate_dataset():
    print("Starting CivicPulse AI dataset validation...\n")

    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATASET_PATH}")

    df = pd.read_csv(DATASET_PATH)

    required_columns = [
        "title",
        "description",
        "department",
        "scenario_group",
        "source",
    ]

    errors = []
    warnings = []

    # 1. Check required columns
    missing_columns = [
        column for column in required_columns if column not in df.columns
    ]

    if missing_columns:
        errors.append(f"Missing columns: {missing_columns}")

    else:
        # 2. Check missing values
        missing_values = df[required_columns].isnull().sum().to_dict()

        for column, count in missing_values.items():
            if count > 0:
                errors.append(f"{column} contains {count} missing values")

        # 3. Check empty text
        for column in ["title", "description"]:
            empty_count = (df[column].fillna("").astype(str).str.strip() == "").sum()

            if empty_count:
                errors.append(f"{column} contains {empty_count} empty values")

        # 4. Check department labels
        invalid_labels = sorted(set(df["department"].dropna()) - set(DEPARTMENTS))

        if invalid_labels:
            errors.append(f"Invalid department labels: {invalid_labels}")

        # 5. Check class distribution
        distribution = df["department"].value_counts().to_dict()

        for department in DEPARTMENTS:
            if distribution.get(department, 0) == 0:
                errors.append(f"No examples found for {department}")

        if distribution:
            counts = list(distribution.values())

            if max(counts) - min(counts) > 20:
                warnings.append("Department distribution is imbalanced")

        # 6. Check duplicate records
        duplicate_count = df.duplicated(
            subset=["title", "description", "department"]
        ).sum()

        if duplicate_count > 0:
            warnings.append(f"{duplicate_count} exact duplicate records found")

        # 7. Check scenario groups
        scenario_group_count = df["scenario_group"].nunique()

        if scenario_group_count < len(DEPARTMENTS):
            warnings.append("Very few scenario groups found")

        # 8. Check dataset source
        sources = df["source"].dropna().unique().tolist()

        if sources != ["synthetic"] and set(sources) != {"synthetic"}:
            warnings.append("Dataset contains unexpected source values")

    # Prepare validation report
    report = {
        "total_records": int(len(df)),
        "department_distribution": {
            str(k): int(v) for k, v in df["department"].value_counts().items()
        },
        "scenario_group_count": (
            int(df["scenario_group"].nunique()) if "scenario_group" in df.columns else 0
        ),
        "duplicate_records": (
            int(duplicate_count) if "department" in df.columns else 0
        ),
        "errors": errors,
        "warnings": warnings,
        "validation_passed": len(errors) == 0,
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    report_path = REPORT_DIR / "dataset_report.json"

    with open(report_path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    print(f"Total records: {len(df)}")
    print(f"Scenario groups: {report['scenario_group_count']}")
    print(f"Errors: {len(errors)}")
    print(f"Warnings: {len(warnings)}")

    if errors:
        print("\nVALIDATION FAILED")

        for error in errors:
            print("ERROR:", error)

    else:
        print("\nDATASET VALIDATION PASSED")

    if warnings:
        print("\nWarnings:")

        for warning in warnings:
            print("WARNING:", warning)

    print(f"\nReport saved to: {report_path}")

    if errors:
        raise ValueError("Dataset validation failed. Fix the errors before training.")


if __name__ == "__main__":
    validate_dataset()
