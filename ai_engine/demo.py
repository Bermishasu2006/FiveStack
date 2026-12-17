"""Reproducible, fictional CivicPulse AI walkthrough."""
import json
import sys

from ai_engine.engine import CivicPulseAI


def main():
    engine = CivicPulseAI()
    if engine.model is None or engine.load_error is not None:
        print("AI model could not be loaded.", file=sys.stderr)
        return 1
    print("Model loaded: yes")
    clear = {"complaint_id": "DEMO-001", "title": "Water pipeline leakage", "description": "A damaged municipal water pipeline is leaking continuously near a residential street. Please repair the damaged pipe.", "location_name": "Demo Residential Street", "latitude": 12.84, "longitude": 80.15, "created_at": "2026-12-17T17:30:00Z", "department_name": "Water Supply", "priority": "High"}
    ambiguous = {"complaint_id": "DEMO-002", "title": "Something is wrong", "description": "There is an issue in my area and I need help.", "location_name": "Demo Residential Street", "latitude": 12.8401, "longitude": 80.15005, "created_at": "2026-12-17T17:35:00Z"}
    history = [{**clear, "complaint_id": "DEMO-000"}]
    for name, complaint, prior in (("Clear complaint", clear, history), ("Ambiguous complaint", ambiguous, [])):
        print(f"\n{name}:\n" + json.dumps(engine.analyze_complaint(complaint, prior), indent=2))
    print("\nNearby incident clusters:")
    print(json.dumps(engine.cluster_complaints([clear, {**clear, "complaint_id": "DEMO-003", "latitude": 12.8401}]), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
