from ai_engine.urgency import detect_urgency
from ai_engine.summarizer import summarize_complaint
from ai_engine.duplicates import find_duplicates
from ai_engine.clustering import cluster_complaints


def priority(text):
    return detect_urgency("", text)["priority"]


def test_urgency_regressions_and_levels():
    assert priority("Electrical sparks are coming from the panel") == "High"
    assert priority("The burst water pipeline is flooding the street") == "High"
    assert priority("There is an electricity interruption in the area") == "Medium"
    assert priority("A continuously leaking damaged municipal water pipeline") == "High"
    assert priority("A water pipe is leaking") == "Medium"
    assert priority("Routine maintenance request") == "Low"
    assert priority("An exposed live wire is beside the school") == "Critical"


def test_negation_does_not_hide_another_hazard():
    assert priority("The drinking water is not contaminated") != "High"
    assert priority("No water leak, but electrical sparks are present") == "High"
    assert priority("No leak and electrical sparks are present") == "High"


def test_extractive_summary_preserves_important_sentences():
    description = ("Residents reported an issue. The damaged water pipeline has leaked for three days near Green Road. "
                   "No one was injured. Water has flooded the entrance and made the road slippery. "
                   "Please send a repair team as soon as possible.")
    result = summarize_complaint("Water pipeline leak", description, max_words=28)
    assert "three days" in result
    assert "No one was injured" in result
    assert "flooded" in result
    assert result in description
    assert len(result.split()) <= 28
    assert summarize_complaint("Title", "Short report.") == "Short report."


def complaint(cid, lat=12.84, lon=80.15, time="2026-12-17T17:30:00Z", title="Water pipeline leakage", text="A damaged water pipeline is leaking near Green Road.", dept="Water Supply"):
    return {"complaint_id": cid, "latitude": lat, "longitude": lon, "created_at": time,
            "title": title, "description": text, "department_name": dept, "priority": "High"}


def test_duplicate_suggestions_require_location_and_time_compatibility():
    current = complaint("a")
    close = complaint("b", lat=12.8401)
    assert find_duplicates(current, [current, close])[0]["complaint_id"] == "b"
    assert find_duplicates(current, [complaint("far", lat=13.1)]) == []
    assert find_duplicates(current, [complaint("old", time="2026-01-01T00:00:00Z")]) == []
    assert find_duplicates(current, [dict(close, latitude=None, longitude=None, location_name=None)]) == []


def test_clustering_is_deterministic_and_validates_inputs():
    items = [complaint("b", lat=12.8401), complaint("a")]
    one = cluster_complaints(items)
    assert one == cluster_complaints(list(reversed(items)))
    assert one[0]["cluster_id"] == "CL-001"
    assert one[0]["complaint_ids"] == ["a", "b"]
    assert one[0]["complaint_count"] == 2
    assert one[0]["highest_priority"] == "High"
    backend_records = [
        dict(item, department_id=1, department_name="Water Supply") for item in items
    ]
    assert cluster_complaints(backend_records)[0]["department_name"] == "Water Supply"
    assert cluster_complaints([items[0], dict(items[1], latitude=100)]) == []
    assert cluster_complaints([items[0], dict(items[1], created_at="bad")]) == []
    assert cluster_complaints([items[0], dict(items[1], complaint_id="b")]) == []
    assert cluster_complaints([items[0], dict(items[1], department_name="Roads")]) == []


def test_unified_analysis_contract():
    from ai_engine.engine import CivicPulseAI
    engine = CivicPulseAI()
    result = engine.analyze_complaint(complaint("x"), [])
    assert {"predicted_department", "confidence", "requires_review", "priority", "summary", "duplicate_matches"} <= result.keys()
