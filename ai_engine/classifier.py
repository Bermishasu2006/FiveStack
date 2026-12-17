
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from ai_engine.preprocessing import clean_text
from ai_engine.config import (
    CONFIDENCE_THRESHOLD,
    MIN_PROBABILITY_MARGIN
)


def create_classifier():
    """
    Create the TF-IDF + Logistic Regression pipeline.
    """

    return Pipeline([
        (
            "tfidf",
            TfidfVectorizer(
                ngram_range=(1, 2),
                min_df=1,
                max_features=10000,
                sublinear_tf=True
            )
        ),
        (
            "classifier",
            LogisticRegression(
                max_iter=1000,
                random_state=42,
                class_weight="balanced"
            )
        )
    ])


def predict_department(model, title, description):
    """
    Predict the department and calculate confidence.
    """

    complaint_text = clean_text(title, description)

    if not complaint_text:
        return {
            "predicted_department": None,
            "confidence": None,
            "second_best_department": None,
            "second_best_confidence": None,
            "probability_margin": None,
            "requires_review": True,
            "review_reason": "Complaint text is empty."
        }

    probabilities = model.predict_proba([complaint_text])[0]

    sorted_indices = probabilities.argsort()[::-1]

    best_index = sorted_indices[0]
    second_index = sorted_indices[1]

    best_department = model.classes_[best_index]
    second_department = model.classes_[second_index]

    confidence = float(probabilities[best_index])
    second_confidence = float(probabilities[second_index])

    margin = confidence - second_confidence

    requires_review = False
    review_reason = None

    if confidence < CONFIDENCE_THRESHOLD:
        requires_review = True
        review_reason = "Prediction confidence is below the threshold."

    elif margin < MIN_PROBABILITY_MARGIN:
        requires_review = True
        review_reason = "Top department predictions are too close."

    return {
        "predicted_department": str(best_department),
        "confidence": confidence,
        "second_best_department": str(second_department),
        "second_best_confidence": second_confidence,
        "probability_margin": float(margin),
        "requires_review": requires_review,
        "review_reason": review_reason
    }
