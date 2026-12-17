import hashlib
from pathlib import Path

import pytest

from ai_engine.engine import CivicPulseAI
from ai_engine.config import MODEL_PATH, DEPARTMENTS

EXPECTED = "0e24e42ae277a904573efd54fb96af901d883017698f2088d90ce7f80da33dc7"


@pytest.fixture(scope="module")
def engine():
    return CivicPulseAI()


def test_trusted_model_hash_metadata_and_classes(engine):
    assert hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() == EXPECTED
    assert engine.model is not None and engine.load_error is None
    assert set(engine.model.classes_) == set(DEPARTMENTS)
    assert engine.metadata["dataset_records"] == 1620
    assert engine.metadata["test_records"] == 270


def test_real_inference_and_confidence_review(engine):
    result = engine.classify("Water pipeline leakage", "A damaged municipal water pipeline is leaking continuously near a residential street. Please repair the damaged pipe.")
    assert result["predicted_department"] == "Water Supply"
    assert 0 <= result["confidence"] <= 1
    assert isinstance(result["requires_review"], bool)
    vague = engine.classify("Something is wrong", "There is an issue in my area and I need help.")
    assert vague["requires_review"] is True


def test_unavailable_model_does_not_leak_error(tmp_path):
    broken = CivicPulseAI(tmp_path / "missing.joblib")
    result = broken.classify("x", "y")
    assert result["requires_review"] is True
    assert "Traceback" not in str(result)
    assert "missing.joblib" not in str(result)


def test_invalid_analyze_input_is_safe(engine):
    result = engine.analyze_complaint({}, [])
    assert result["requires_review"] is True
    assert result["priority"] in {"Low", "Medium", "High", "Critical"}

