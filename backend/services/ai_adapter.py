"""Lazy, validated adapter for the optional CivicPulse AI package."""

import importlib
import math

from flask import current_app


VALID_DEPARTMENTS = {
    "Water Supply", "Roads", "Electricity", "Sanitation", "Health", "Police",
}
VALID_PRIORITIES = {"Low", "Medium", "High", "Critical"}


class AIOutputError(ValueError):
    """Raised when model output cannot be safely used for routing."""


def _valid_priority(value):
    return value if isinstance(value, str) and value in VALID_PRIORITIES else None


def _finite_confidence(value):
    return (
        isinstance(value, (int, float)) and not isinstance(value, bool)
        and math.isfinite(value) and 0 <= value <= 1
    )


def independent_urgency(title, description):
    """Use a standalone urgency module only when it exposes a real function."""
    try:
        module = importlib.import_module("ai_engine.urgency")
        detector = getattr(module, "detect_urgency", None)
        if not callable(detector):
            return None
        result = detector(title, description)
        if not isinstance(result, dict) or _valid_priority(result.get("priority")) is None:
            return None
        reason = result.get("urgency_reason", result.get("reason"))
        return {
            "priority": result["priority"],
            "urgency_reason": reason.strip() if isinstance(reason, str) and reason.strip() else None,
        }
    except Exception:
        return None


class AIAdapter:
    def __init__(self, enabled=False, engine_factory=None):
        self.enabled = bool(enabled)
        self.engine_factory = engine_factory
        self._engine = None

    def _load_engine(self):
        if self._engine is not None:
            return self._engine
        factory = self.engine_factory
        if factory is None:
            module = importlib.import_module("ai_engine.engine")
            factory = getattr(module, "CivicPulseAI")
        self._engine = factory()
        # A successfully constructed wrapper can still have failed to load its
        # model. Treat that state as unavailable so callers use safe review.
        if hasattr(self._engine, "model") and getattr(self._engine, "model") is None:
            raise AIOutputError("The AI model is unavailable.")
        if getattr(self._engine, "load_error", None) is not None:
            raise AIOutputError("The AI model is unavailable.")
        if not callable(getattr(self._engine, "analyze_complaint", None)) and not callable(
            getattr(self._engine, "classify", None)
        ):
            raise AIOutputError("The AI engine does not expose a supported classification method.")
        return self._engine

    @staticmethod
    def fallback(reason, urgency=None):
        urgency = urgency or {}
        priority = _valid_priority(urgency.get("priority")) or "Medium"
        urgency_reason = urgency.get("urgency_reason")
        if not urgency_reason:
            urgency_reason = (
                f"Provisional {priority} priority; urgency assessment is unavailable pending human review."
            )
        return {
            "available": False,
            "predicted_department": None,
            "confidence": None,
            "requires_review": True,
            "review_reason": reason,
            "priority": priority,
            "urgency_reason": urgency_reason,
            "summary": None,
            "duplicate_matches": [],
        }

    def analyze(self, complaint, historical_complaints):
        independent = independent_urgency(complaint["title"], complaint["description"])
        if not self.enabled:
            return self.fallback(
                "AI analysis is disabled; human review is required."
            )

        try:
            engine = self._load_engine()
            analyzer = getattr(engine, "analyze_complaint", None)
            if callable(analyzer):
                output = analyzer(complaint, historical_complaints)
                if not isinstance(output, dict):
                    raise AIOutputError("AI analysis returned an invalid result.")
                raw_classification = output
                urgency = {
                    "priority": output.get("priority"),
                    "urgency_reason": output.get("urgency_reason"),
                }
                raw_summary = output.get("summary")
                raw_duplicates = output.get("duplicate_matches", [])
            else:
                raw_classification = engine.classify(
                    complaint["title"], complaint["description"]
                )
                if not isinstance(raw_classification, dict):
                    raise AIOutputError("AI classification returned an invalid result.")
                urgency_method = getattr(engine, "detect_urgency", None)
                urgency = urgency_method(complaint["title"], complaint["description"]) if callable(urgency_method) else {}
                summary_method = getattr(engine, "summarize", None)
                raw_summary = summary_method(complaint["title"], complaint["description"]) if callable(summary_method) else None
                duplicates_method = getattr(engine, "find_duplicates", None)
                raw_duplicates = duplicates_method(complaint, historical_complaints) if callable(duplicates_method) else []

            department = raw_classification.get("predicted_department")
            confidence = raw_classification.get("confidence")
            requires_review = raw_classification.get("requires_review")
            if department is not None and department not in VALID_DEPARTMENTS:
                raise AIOutputError("AI returned a department outside the approved list.")
            if confidence is not None and not _finite_confidence(confidence):
                raise AIOutputError("AI returned an invalid confidence value.")
            if department is not None and confidence is None:
                raise AIOutputError("AI returned a department without confidence.")
            if not isinstance(requires_review, bool):
                raise AIOutputError("AI returned an invalid review decision.")
            if department is None and not requires_review:
                raise AIOutputError("AI returned no department without requiring review.")

            if not isinstance(urgency, dict):
                urgency = {}
            priority = _valid_priority(urgency.get("priority"))
            urgency_reason = urgency.get("urgency_reason", urgency.get("reason"))
            if not priority:
                # Keep a valid engine assessment authoritative. The standalone
                # rules are a fallback for older engines with no urgency output.
                priority = _valid_priority((independent or {}).get("priority"))
                urgency_reason = (independent or {}).get("urgency_reason")
            if not priority:
                priority = "Medium"
                urgency_reason = (
                    f"Provisional {priority} priority; urgency assessment is unavailable pending human review."
                )
            elif not isinstance(urgency_reason, str) or not urgency_reason.strip():
                urgency_reason = f"Priority {priority} was returned by the configured urgency analysis."

            review_reason = raw_classification.get("review_reason")
            if requires_review and (not isinstance(review_reason, str) or not review_reason.strip()):
                review_reason = "AI marked this complaint for human review."
            return {
                "available": True,
                "predicted_department": department,
                "confidence": float(confidence) if confidence is not None else None,
                "requires_review": requires_review,
                "review_reason": review_reason.strip() if isinstance(review_reason, str) and review_reason.strip() else None,
                "priority": priority,
                "urgency_reason": urgency_reason,
                "summary": raw_summary.strip() if isinstance(raw_summary, str) and raw_summary.strip() else None,
                "duplicate_matches": raw_duplicates if isinstance(raw_duplicates, list) else [],
            }
        except Exception:
            current_app.logger.warning("AI analysis unavailable or invalid; complaint sent to human review.")
            return self.fallback(
                "AI analysis was unavailable or invalid; human review is required.", independent
            )

    def cluster_complaints(self, complaints):
        """Return clustering output only from an enabled compatible engine."""
        if not self.enabled:
            return False, []
        try:
            engine = self._load_engine()
            cluster_method = getattr(engine, "cluster_complaints", None)
            if not callable(cluster_method):
                return False, []
            return True, cluster_method(complaints)
        except Exception:
            current_app.logger.warning("AI clustering unavailable; returning no clusters.")
            return False, []


def get_ai_adapter():
    adapter = current_app.extensions.get("civicpulse_ai_adapter")
    if adapter is None:
        adapter = AIAdapter(
            enabled=current_app.config.get("AI_ENABLED", False),
            engine_factory=current_app.config.get("AI_ENGINE_FACTORY"),
        )
        current_app.extensions["civicpulse_ai_adapter"] = adapter
    return adapter
