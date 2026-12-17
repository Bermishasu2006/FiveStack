
from pathlib import Path

# Main AI engine directory
BASE_DIR = Path(__file__).resolve().parent

# Project directories
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports"

# Dataset path
DATASET_PATH = DATA_DIR / "complaints_dataset.csv"

# Model path
MODEL_PATH = MODEL_DIR / "department_classifier.joblib"

# Civic complaint departments
DEPARTMENTS = [
    "Water Supply",
    "Roads",
    "Electricity",
    "Sanitation",
    "Health",
    "Police"
]

# Reproducibility
RANDOM_SEED = 42

# Initial routing thresholds (to be evaluated and tuned)
CONFIDENCE_THRESHOLD = 0.65
MIN_PROBABILITY_MARGIN = 0.15
