"""Workflow tests. FakeEngine cases are test doubles, not trained-model results."""

import json
import pytest
from werkzeug.security import generate_password_hash

from backend.app import create_app
from backend.database import get_db
from backend.services.ai_adapter import AIAdapter


ORIGIN = "http://localhost:5173"
HEADERS = {"Origin": ORIGIN}
PASSWORD = "WorkflowPass123!"


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "workflow-test-session-secret",
        "DATABASE": str(tmp_path / "workflow.sqlite"),
        "TRUSTED_ORIGINS": (ORIGIN,),
        "AI_ENABLED": False,
    })
    with app.app_context():
        db = get_db()
        for name, email, role, department_id in (
            ("Central Admin", "central@workflow.test", "central_admin", None),
            ("Water Officer", "water@workflow.test", "department_admin", 1),
            ("Road Officer", "roads@workflow.test", "department_admin", 2),
            ("Citizen One", "one@workflow.test", "citizen", None),
            ("Citizen Two", "two@workflow.test", "citizen", None),
        ):
            db.execute(
                "INSERT INTO users (name,email,password_hash,role,department_id) VALUES (?, ?, ?, ?, ?)",
                (name, email, generate_password_hash(PASSWORD), role, department_id),
            )
        db.commit()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


class FakeEngine:
    """Deterministic test double; never the repository's trained model."""

    def __init__(self, result=None, error=None):
        self.result = result or {
            "predicted_department": "Water Supply",
            "confidence": 0.91,
            "requires_review": False,
            "review_reason": None,
            "priority": "High",
            "urgency_reason": "Test double urgency output.",
            "summary": "Test double summary.",
            "duplicate_matches": [],
        }
        self.error = error

    def analyze_complaint(self, complaint, historical_complaints):
        if self.error:
            raise self.error
        return self.result


def use_fake_ai(app, result=None, error=None):
    app.extensions["civicpulse_ai_adapter"] = AIAdapter(
        enabled=True,
        engine_factory=lambda: FakeEngine(result=result, error=error),
    )


def login(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD}, headers=HEADERS)
    assert response.status_code == 200


def submit(client, **payload):
    values = {
        "title": "Water leak",
        "description": "A pipe is leaking near the public library.",
        "location_name": "Library Road",
    }
    values.update(payload)
    return client.post("/api/complaints", json=values, headers=HEADERS)


def create_review_complaint(client, **payload):
    login(client, "one@workflow.test")
    response = submit(client, **payload)
    assert response.status_code == 201
    return response.get_json()["data"]


def assign(client, complaint_id, department_id=1, remarks="Reviewed and routed"):
    return client.patch(
        f"/api/admin/complaints/{complaint_id}/assign",
        json={"department_id": department_id, "remarks": remarks},
        headers=HEADERS,
    )


def test_submission_uses_safe_fallback_and_citizen_safe_serialization(client):
    login(client, "one@workflow.test")
    response = submit(client, role="central_admin", confidence=0.99, department_id=1, status="Resolved")
    assert response.status_code == 201
    complaint = response.get_json()["data"]
    assert complaint["complaint_id"] == "CP-0001"
    assert complaint["status"] == "Under Review"
    assert complaint["description"] == "A pipe is leaking near the public library."
    assert complaint["department_id"] is None
    assert complaint["department_name"] is None
    assert "confidence" not in complaint
    assert "predicted_department" not in complaint
    assert "review_reason" not in complaint
    assert "duplicate_matches" not in complaint
    assert [item["status"] for item in complaint["status_history"]] == ["Submitted", "Under Review"]
    assert all("AI analysis" not in item["remarks"] for item in complaint["status_history"])


@pytest.mark.parametrize("payload", [
    {"title": "", "description": "Description", "location_name": "Somewhere"},
    {"title": "Title", "description": " ", "location_name": "Somewhere"},
    {"title": "Title", "description": "Description", "location_name": ""},
    {"title": "Title", "description": "Description"},
])
def test_invalid_complaint_fields_are_rejected(client, payload):
    login(client, "one@workflow.test")
    response = client.post("/api/complaints", json=payload, headers=HEADERS)
    assert response.status_code == 400
    assert response.get_json()["success"] is False


@pytest.mark.parametrize("latitude,longitude", [
    (12.3, None),
    (None, 80.1),
    (91, 80),
    (-91, 80),
    (12, 181),
    (12, -181),
    (float("nan"), 80),
    (12, float("inf")),
    (10 ** 1000, 80),
    (True, 80),
    ("12.3", 80),
])
def test_invalid_coordinate_pairs_are_rejected(client, latitude, longitude):
    login(client, "one@workflow.test")
    response = submit(client, latitude=latitude, longitude=longitude)
    assert response.status_code == 400


def test_missing_coordinates_are_allowed_and_ids_are_unique(client):
    login(client, "one@workflow.test")
    first = submit(client).get_json()["data"]
    second = submit(client).get_json()["data"]
    assert first["latitude"] is None and first["longitude"] is None
    assert first["complaint_id"] != second["complaint_id"]
    assert first["complaint_id"].startswith("CP-")


def test_complaints_persist_across_app_restart(client, app):
    first = create_review_complaint(client)
    restarted = create_app({
        "TESTING": True,
        "SECRET_KEY": "workflow-test-session-secret",
        "DATABASE": app.config["DATABASE"],
        "TRUSTED_ORIGINS": (ORIGIN,),
        "AI_ENABLED": False,
    })
    restarted_client = restarted.test_client()
    login(restarted_client, "one@workflow.test")
    response = restarted_client.get("/api/complaints/my")
    assert response.status_code == 200
    assert [item["complaint_id"] for item in response.get_json()["data"]] == [first["complaint_id"]]


def test_citizens_only_see_their_own_complaints(client):
    complaint = create_review_complaint(client)
    login(client, "two@workflow.test")
    assert client.get("/api/complaints/my").get_json()["data"] == []
    response = client.get(f"/api/complaints/{complaint['complaint_id']}")
    assert response.status_code == 404


def test_ai_disabled_fallback_has_explicit_internal_state(app, client):
    original_description = "  Exact citizen wording retained.  "
    complaint = create_review_complaint(client, description=original_description)
    login(client, "central@workflow.test")
    internal = client.get(f"/api/complaints/{complaint['complaint_id']}").get_json()["data"]
    assert internal["predicted_department"] is None
    assert internal["confidence"] is None
    assert internal["requires_review"] is True
    assert "disabled" in internal["review_reason"].lower()
    assert internal["priority"] == "Medium"
    assert "Provisional Medium priority" in internal["urgency_reason"]
    with app.app_context():
        stored = get_db().execute("SELECT analysis_state, description FROM complaints").fetchone()
        assert stored["analysis_state"] == "unavailable"
        assert stored["description"] == original_description


def test_ai_import_failure_falls_back_without_losing_complaint(app, client):
    app.config["AI_ENABLED"] = True
    app.extensions["civicpulse_ai_adapter"] = AIAdapter(
        enabled=True,
        engine_factory=lambda: (_ for _ in ()).throw(ImportError("simulated optional engine unavailable")),
    )
    login(client, "one@workflow.test")
    response = submit(client)
    assert response.status_code == 201
    assert response.get_json()["data"]["status"] == "Under Review"
    with app.app_context():
        row = get_db().execute("SELECT COUNT(*) AS count FROM complaints").fetchone()
        assert row["count"] == 1


def test_ai_inference_exception_uses_review_fallback(app, client):
    use_fake_ai(app, error=RuntimeError("fictional test inference failure"))
    complaint = create_review_complaint(client)
    assert complaint["status"] == "Under Review"
    login(client, "central@workflow.test")
    internal = client.get(f"/api/complaints/{complaint['complaint_id']}").get_json()["data"]
    assert internal["confidence"] is None
    assert internal["predicted_department"] is None
    assert internal["requires_review"]


@pytest.mark.parametrize("patch", [
    {"confidence": float("nan")},
    {"confidence": 1.1},
    {"confidence": -0.1},
    {"predicted_department": "Unapproved Department"},
    {"requires_review": "false"},
])
def test_malformed_ai_outputs_fall_back_to_human_review(app, client, patch):
    result = {
        "predicted_department": "Water Supply", "confidence": 0.91,
        "requires_review": False, "priority": "High", "summary": "Test double",
    }
    result.update(patch)
    use_fake_ai(app, result=result)
    complaint = create_review_complaint(client)
    assert complaint["status"] == "Under Review"
    login(client, "central@workflow.test")
    internal = client.get(f"/api/complaints/{complaint['complaint_id']}").get_json()["data"]
    assert internal["confidence"] is None
    assert internal["predicted_department"] is None


def test_confident_ai_routing_uses_labelled_test_double(app, client):
    use_fake_ai(app)
    complaint = create_review_complaint(client)
    assert complaint["status"] == "Assigned"
    assert complaint["department_id"] == 1
    login(client, "central@workflow.test")
    internal = client.get(f"/api/complaints/{complaint['complaint_id']}").get_json()["data"]
    assert internal["predicted_department"] == "Water Supply"
    assert internal["confidence"] == pytest.approx(0.91)
    assert internal["priority"] == "High"
    assert internal["summary"] == "Test double summary."


def test_trusted_model_routes_real_water_complaint_in_temporary_database(app, client):
    from ai_engine.engine import CivicPulseAI

    app.extensions["civicpulse_ai_adapter"] = AIAdapter(
        enabled=True, engine_factory=CivicPulseAI,
    )
    complaint = create_review_complaint(
        client,
        title="Water pipeline leakage",
        description="A damaged municipal water pipeline is leaking continuously near a residential street. Please repair the damaged pipe.",
    )
    assert complaint["status"] == "Assigned"
    assert complaint["department_id"] == 1
    assert "priority" not in complaint  # Citizen serializer remains privacy-safe.
    assert complaint["complaint_id"].startswith("CP-")
    login(client, "central@workflow.test")
    internal = client.get(f"/api/complaints/{complaint['complaint_id']}").get_json()["data"]
    assert internal["priority"] == "High"
    assert internal["summary"].startswith("A damaged municipal water pipeline")


def test_trusted_model_sends_ambiguous_complaint_to_review(app, client):
    from ai_engine.engine import CivicPulseAI

    app.extensions["civicpulse_ai_adapter"] = AIAdapter(
        enabled=True, engine_factory=CivicPulseAI,
    )
    complaint = create_review_complaint(
        client, title="Something is wrong",
        description="There is an issue in my area and I need help.",
    )
    assert complaint["status"] == "Under Review"
    assert complaint["department_id"] is None
    assert complaint["complaint_id"].startswith("CP-")


def test_uncertain_ai_routing_preserves_prediction_but_leaves_assignment_null(app, client):
    use_fake_ai(app, result={
        "predicted_department": "Roads", "confidence": 0.52,
        "requires_review": True, "review_reason": "Test double marked this uncertain.",
        "priority": "Low", "urgency_reason": "Test double urgency output.",
        "summary": "Test double summary.", "duplicate_matches": [],
    })
    complaint = create_review_complaint(client)
    assert complaint["status"] == "Under Review"
    assert complaint["department_id"] is None
    login(client, "central@workflow.test")
    internal = client.get(f"/api/complaints/{complaint['complaint_id']}").get_json()["data"]
    assert internal["predicted_department"] == "Roads"
    assert internal["confidence"] == pytest.approx(0.52)


def test_admin_review_queue_and_assignment_preserve_ai_prediction(app, client):
    use_fake_ai(app, result={
        "predicted_department": "Roads", "confidence": 0.52,
        "requires_review": True, "review_reason": "Ambiguous test double result.",
        "priority": "Medium", "urgency_reason": "Test double urgency output.",
        "summary": "Test double summary.", "duplicate_matches": [],
    })
    complaint = create_review_complaint(client)
    login(client, "central@workflow.test")
    queue = client.get("/api/admin/review-queue").get_json()["data"]
    assert [item["complaint_id"] for item in queue] == [complaint["complaint_id"]]
    assigned = assign(client, complaint["complaint_id"], 1)
    assert assigned.status_code == 200
    updated = assigned.get_json()["data"]
    assert updated["status"] == "Assigned"
    assert updated["department_id"] == 1
    assert updated["predicted_department"] == "Roads"
    assert updated["confidence"] == pytest.approx(0.52)
    assert client.get("/api/admin/review-queue").get_json()["data"] == []


def test_assignment_validates_department_and_rejects_reassignment(client):
    complaint = create_review_complaint(client)
    login(client, "central@workflow.test")
    assert assign(client, complaint["complaint_id"], 999).status_code == 400
    assert assign(client, complaint["complaint_id"], True).status_code == 400
    assert assign(client, complaint["complaint_id"], remarks=" ").status_code == 400
    assert assign(client, complaint["complaint_id"], 1).status_code == 200
    assert assign(client, complaint["complaint_id"], 2).status_code == 409


def test_department_queue_and_details_are_isolated_by_department(client):
    complaint = create_review_complaint(client)
    login(client, "central@workflow.test")
    assert assign(client, complaint["complaint_id"], 1).status_code == 200
    login(client, "roads@workflow.test")
    assert client.get("/api/department/complaints").get_json()["data"] == []
    assert client.get(f"/api/complaints/{complaint['complaint_id']}").status_code == 404
    login(client, "water@workflow.test")
    assert len(client.get("/api/department/complaints").get_json()["data"]) == 1
    assert client.get(f"/api/complaints/{complaint['complaint_id']}").status_code == 200


def test_department_status_lifecycle_requires_resolution_remarks_and_records_history(client):
    complaint = create_review_complaint(client)
    login(client, "central@workflow.test")
    assert assign(client, complaint["complaint_id"], 1).status_code == 200
    assert client.patch(
        f"/api/department/complaints/{complaint['complaint_id']}/status",
        json={"status": "Resolved", "remarks": "Too early"}, headers=HEADERS,
    ).status_code == 403
    login(client, "water@workflow.test")
    url = f"/api/department/complaints/{complaint['complaint_id']}/status"
    assert client.patch(url, json={"status": "Resolved", "remarks": "Too early"}, headers=HEADERS).status_code == 409
    assert client.patch(url, json={"status": "Invalid"}, headers=HEADERS).status_code == 400
    in_progress = client.patch(url, json={"status": "In Progress"}, headers=HEADERS)
    assert in_progress.status_code == 200
    assert in_progress.get_json()["data"]["status"] == "In Progress"
    missing_remarks = client.patch(url, json={"status": "Resolved", "remarks": " "}, headers=HEADERS)
    assert missing_remarks.status_code == 400
    resolved = client.patch(url, json={"status": "Resolved", "remarks": "Pipe repaired and area checked."}, headers=HEADERS)
    assert resolved.status_code == 200
    result = resolved.get_json()["data"]
    assert result["resolution_remarks"] == "Pipe repaired and area checked."
    assert [item["status"] for item in result["status_history"]] == [
        "Submitted", "Under Review", "Assigned", "In Progress", "Resolved",
    ]
    assert client.patch(url, json={"status": "In Progress"}, headers=HEADERS).status_code == 409
    login(client, "one@workflow.test")
    citizen_result = client.get(f"/api/complaints/{complaint['complaint_id']}").get_json()["data"]
    assert citizen_result["resolution_remarks"] == "Pipe repaired and area checked."
    assert citizen_result["status_history"][-1]["remarks"] == "Pipe repaired and area checked."
    assert "confidence" not in citizen_result


def test_citizen_history_redacts_internal_assignment_notes(client):
    complaint = create_review_complaint(client)
    login(client, "central@workflow.test")
    assert assign(client, complaint["complaint_id"], 1, "PRIVATE INTERNAL ROUTING NOTE").status_code == 200
    login(client, "one@workflow.test")
    result = client.get(f"/api/complaints/{complaint['complaint_id']}").get_json()["data"]
    assert "PRIVATE INTERNAL ROUTING NOTE" not in json.dumps(result)
    assert result["status_history"][-1]["remarks"] == "Your complaint has been assigned."


def test_duplicate_matches_are_persisted_and_filtered_for_authorized_users(app, client):
    first = create_review_complaint(client)
    login(client, "central@workflow.test")
    assert assign(client, first["complaint_id"], 2).status_code == 200

    fake_result = {
        "predicted_department": "Water Supply", "confidence": 0.91,
        "requires_review": False, "priority": "High", "summary": "Test double",
        "duplicate_matches": [
            {"complaint_id": first["complaint_id"], "similarity": 0.83},
            {"complaint_id": "CP-0002", "similarity": 0.90},
            {"complaint_id": "CP-999999", "similarity": 0.99},
            {"complaint_id": first["complaint_id"], "similarity": float("nan")},
        ],
    }
    use_fake_ai(app, result=fake_result)
    login(client, "two@workflow.test")
    second_response = submit(client, title="Another leak")
    assert second_response.status_code == 201
    second_id = second_response.get_json()["data"]["complaint_id"]
    assert second_response.get_json()["data"].get("duplicate_matches") is None

    login(client, "central@workflow.test")
    central = client.get(f"/api/complaints/{second_id}").get_json()["data"]
    assert central["duplicate_matches"] == [{
        "complaint_id": first["complaint_id"], "title": first["title"], "similarity": pytest.approx(0.83),
    }]
    assert assign(client, second_id, 1).status_code == 409  # confident routing is not assignable

    login(client, "water@workflow.test")
    water = client.get(f"/api/complaints/{second_id}").get_json()["data"]
    assert water["duplicate_matches"] == []
    login(client, "roads@workflow.test")
    assert client.get(f"/api/complaints/{second_id}").status_code == 404


def test_new_state_changing_complaint_route_enforces_trusted_origin(client):
    login(client, "one@workflow.test")
    assert submit(client, latitude=1.0, longitude=2.0).status_code == 201
    denied = client.post(
        "/api/complaints",
        json={"title": "T", "description": "D", "location_name": "L"},
        headers={"Origin": "https://attacker.example"},
    )
    assert denied.status_code == 403


def test_restart_recovers_old_pending_submission_to_human_review(app):
    with app.app_context():
        db = get_db()
        db.execute(
            """INSERT INTO complaints
               (complaint_id,citizen_id,title,description,location_name,status,analysis_state,review_reason)
               VALUES ('CP-OLD',4,'Old','Original description','Old Street','Submitted','pending','pending')"""
        )
        pk = db.execute("SELECT id FROM complaints WHERE complaint_id = 'CP-OLD'").fetchone()["id"]
        db.execute("INSERT INTO status_history (complaint_id,status,remarks) VALUES (?, 'Submitted', 'Complaint received')", (pk,))
        db.execute("UPDATE complaints SET created_at = '2000-01-01T00:00:00Z' WHERE id = ?", (pk,))
        db.commit()
    restarted = create_app({
        "TESTING": True, "SECRET_KEY": "workflow-test-session-secret",
        "DATABASE": app.config["DATABASE"], "TRUSTED_ORIGINS": (ORIGIN,), "AI_ENABLED": False,
    })
    with restarted.app_context():
        row = get_db().execute("SELECT id, status, analysis_state, predicted_department, confidence FROM complaints WHERE complaint_id='CP-OLD'").fetchone()
        assert tuple(row)[1:] == ("Under Review", "unavailable", None, None)
        history = get_db().execute("SELECT status FROM status_history WHERE complaint_id = ? ORDER BY id", (row["id"],)).fetchall()
        assert [entry["status"] for entry in history] == ["Submitted", "Under Review"]


def test_tamil_translation_persistence_and_role_safe_serialization(app):
    class Translator:
        provider_id = "test-double"
        ready = True

        def translate(self, text, source_language, target_language):
            return "Water supply pipe leaking near public library"

    app.extensions["civicpulse_translation_provider"] = Translator()
    seen = []

    class CapturingEngine:
        def analyze_complaint(self, complaint, historical_complaints):
            seen.append((complaint, historical_complaints))
            return FakeEngine().result

    app.extensions["civicpulse_ai_adapter"] = AIAdapter(
        enabled=True, engine_factory=CapturingEngine,
    )
    client = app.test_client()
    login(client, "one@workflow.test")
    response = submit(client, title="குடிநீர் பிரச்சனை", description="எங்கள் தெருவில் குழாய் கசிகிறது")
    assert response.status_code == 201
    complaint_id = response.get_json()["data"]["complaint_id"]
    citizen_record = client.get(f"/api/complaints/{complaint_id}", headers=HEADERS).get_json()["data"]
    assert citizen_record["title"] == "குடிநீர் பிரச்சனை"
    assert citizen_record["detected_language"] == "ta"
    assert citizen_record["translation_status"] == "translated"
    assert "processed_description" not in citizen_record
    assert "confidence" not in citizen_record
    with app.app_context():
        row = get_db().execute(
            "SELECT title,description,processed_title,processed_description,translation_provider FROM complaints WHERE complaint_id=?",
            (complaint_id,),
        ).fetchone()
        assert row["title"] == "குடிநீர் பிரச்சனை"
        assert row["description"] == "எங்கள் தெருவில் குழாய் கசிகிறது"
        assert row["processed_description"] == "Water supply pipe leaking near public library"
        assert row["translation_provider"] == "test-double"
    assert seen[0][0]["title"] == "Water supply pipe leaking near public library"
    assert seen[0][0]["description"] == "Water supply pipe leaking near public library"


@pytest.mark.parametrize("language", [["ta"], {}, 2, "fr"])
def test_invalid_complaint_language_is_json_400(client, language):
    login(client, "one@workflow.test")
    response = submit(client, complaint_language=language)
    assert response.status_code == 400
    assert response.is_json
    assert response.get_json()["success"] is False
