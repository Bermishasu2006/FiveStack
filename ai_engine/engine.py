
import joblib
from pathlib import Path

from ai_engine.config import MODEL_PATH
from ai_engine.classifier import predict_department
from ai_engine.urgency import detect_urgency
from ai_engine.summarizer import summarize_complaint
from ai_engine.duplicates import find_duplicates
from ai_engine.clustering import cluster_complaints


class CivicPulseAI:

    def __init__(self, model_path=None):
        self.model_path = Path(model_path) if model_path else MODEL_PATH
        self.model = None
        self.metadata = {}
        self.load_error = None

        try:
            artifact = joblib.load(self.model_path)

            if isinstance(artifact, dict) and "model" in artifact:
                self.model = artifact["model"]
                self.metadata = artifact.get("metadata", {})
            else:
                self.model = artifact

        except Exception as error:
            self.load_error = str(error)

    def classify(self, title, description):
        if self.model is None or self.load_error is not None:
            return {
                "predicted_department": None,
                "confidence": None,
                "requires_review": True,
                "review_reason": (
                    "AI model unavailable. Manual review required."
                )
            }

        try:
            return predict_department(
                self.model, title, description
            )
        except Exception as error:
            return {
                "predicted_department": None,
                "confidence": None,
                "requires_review": True,
                "review_reason": "Classification failed. Manual review required."
            }

    def detect_urgency(self, title, description):
        return detect_urgency(title, description)

    def summarize(self, title, description):
        return summarize_complaint(title, description)

    def find_duplicates(self, complaint, historical_complaints):
        return find_duplicates(complaint, historical_complaints or [])

    def cluster_complaints(self, complaints):
        return cluster_complaints(complaints or [])

    def analyze_complaint(self, complaint, historical_complaints=None):
        title = complaint.get("title", "")
        description = complaint.get("description", "")

        classification = self.classify(title, description)
        urgency = self.detect_urgency(title, description)
        summary = self.summarize(title, description)

        duplicates = self.find_duplicates(
            complaint,
            historical_complaints or []
        )

        return {
            "predicted_department": classification.get(
                "predicted_department"
            ),
            "confidence": classification.get("confidence"),
            "requires_review": classification.get(
                "requires_review", True
            ),
            "review_reason": classification.get("review_reason"),
            "priority": urgency["priority"],
            "urgency_reason": urgency["urgency_reason"],
            "summary": summary,
            "duplicate_matches": duplicates
        }
