"""Analytics, map privacy, and cluster API validation tests."""

from datetime import datetime, timedelta, timezone

import pytest
from werkzeug.security import generate_password_hash

from backend.app import create_app
from backend.database import get_db
from backend.services.ai_adapter import AIAdapter


ORIGIN = "http://localhost:5173"
HEADERS = {"Origin": ORIGIN}
PASSWORD = "AnalyticsPass123!"


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "analytics-test-secret",
        "DATABASE": str(tmp_path / "analytics.sqlite"),
        "TRUSTED_ORIGINS": (ORIGIN,),
        "AI_ENABLED": False,
    })
    with app.app_context():
        db = get_db()
        for name, email, role, department_id in (
            ("Analytics Admin", "central@analytics.test", "central_admin", None),
            ("Water Officer", "water@analytics.test", "department_admin", 1),
            ("Citizen", "citizen@analytics.test", "citizen", None),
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


def login(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD}, headers=HEADERS)
    assert response.status_code == 200


def insert_complaint(app, complaint_id, *, department_id=None, status="Under Review", priority="Medium",
                     latitude=None, longitude=None, created_at=None):
    with app.app_context():
        db = get_db()
        cursor = db.execute(
            """INSERT INTO complaints
               (complaint_id,citizen_id,title,description,location_name,latitude,longitude,
                department_id,status,priority,analysis_state)
               VALUES (?,3,?,?,?,?,?,?,?,?,'complete')""",
            (complaint_id, f"Title {complaint_id}", "Fictional public issue", "Fictional Civic Plaza",
             latitude, longitude, department_id, status, priority),
        )
        if created_at:
            db.execute("UPDATE complaints SET created_at = ? WHERE id = ?", (created_at, cursor.lastrowid))
        db.commit()
        return complaint_id


def test_empty_analytics_has_all_zero_categories_and_seven_ordered_days(client):
    login(client, "central@analytics.test")
    response = client.get("/api/admin/analytics")
    assert response.status_code == 200
    result = response.get_json()["data"]
    assert {key: result[key] for key in (
        "total_complaints", "pending_review", "assigned", "in_progress", "resolved", "urgent_unresolved",
    )} == {
        "total_complaints": 0, "pending_review": 0, "assigned": 0,
        "in_progress": 0, "resolved": 0, "urgent_unresolved": 0,
    }
    assert len(result["by_department"]) == 6
    assert all(row["count"] == 0 for row in result["by_department"])
    assert [row["status"] for row in result["by_status"]] == [
        "Submitted", "Under Review", "Assigned", "In Progress", "Resolved",
    ]
    assert all(row["count"] == 0 for row in result["by_status"])
    assert [row["priority"] for row in result["by_priority"]] == ["Low", "Medium", "High", "Critical"]
    assert all(row["count"] == 0 for row in result["by_priority"])
    dates = [row["date"] for row in result["daily_trend"]]
    assert len(dates) == 7
    assert dates == sorted(dates)
    assert all(row["count"] == 0 for row in result["daily_trend"])


def test_analytics_counts_actual_records_by_department_status_priority_and_urgency(client, app):
    insert_complaint(app, "CP-A1", department_id=None, status="Under Review", priority="High")
    insert_complaint(app, "CP-A2", department_id=1, status="Assigned", priority="Critical")
    insert_complaint(app, "CP-A3", department_id=1, status="In Progress", priority="Low")
    insert_complaint(app, "CP-A4", department_id=2, status="Resolved", priority="High")
    login(client, "central@analytics.test")
    result = client.get("/api/admin/analytics").get_json()["data"]
    assert result["total_complaints"] == 4
    assert result["pending_review"] == 1
    assert result["assigned"] == 1
    assert result["in_progress"] == 1
    assert result["resolved"] == 1
    assert result["urgent_unresolved"] == 2
    by_department = {row["department_id"]: row["count"] for row in result["by_department"]}
    assert by_department == {1: 2, 2: 1, 3: 0, 4: 0, 5: 0, 6: 0}
    by_status = {row["status"]: row["count"] for row in result["by_status"]}
    assert by_status == {"Submitted": 0, "Under Review": 1, "Assigned": 1, "In Progress": 1, "Resolved": 1}
    by_priority = {row["priority"]: row["count"] for row in result["by_priority"]}
    assert by_priority == {"Low": 1, "Medium": 0, "High": 2, "Critical": 1}


def test_daily_trend_uses_asia_kolkata_days_and_includes_zero_days(client, app):
    now = datetime.now(timezone.utc)
    timestamps = [now - timedelta(seconds=10), now - timedelta(seconds=20), now - timedelta(days=2)]
    old = now - timedelta(days=8)
    for index, stamp in enumerate((*timestamps, old), start=1):
        insert_complaint(
            app, f"CP-D{index}", status="Submitted",
            created_at=stamp.isoformat(timespec="microseconds").replace("+00:00", "Z"),
        )
    login(client, "central@analytics.test")
    trend = client.get("/api/admin/analytics").get_json()["data"]["daily_trend"]
    assert [row["date"] for row in trend] == sorted(row["date"] for row in trend)
    counts = {row["date"]: row["count"] for row in trend}
    today = now.astimezone(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
    two_days_ago = (now - timedelta(days=2)).astimezone(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
    assert counts[today] == 2
    assert counts[two_days_ago] == 1
    assert sum(counts.values()) == 3
    assert any(count == 0 for count in counts.values())


def test_heatmap_returns_only_valid_record_coordinates_without_personal_data(client, app):
    insert_complaint(app, "CP-H1", department_id=1, status="Assigned", priority="High", latitude=12.84, longitude=80.15)
    insert_complaint(app, "CP-H2", department_id=None, status="Under Review", priority="Medium", latitude=-89.9, longitude=-179.9)
    with app.app_context():
        db = get_db()
        db.execute("PRAGMA ignore_check_constraints = ON")
        db.execute(
            """INSERT INTO complaints (complaint_id,citizen_id,title,description,location_name,
                   latitude,longitude,status,priority,analysis_state)
               VALUES ('CP-BAD',3,'Bad','Invalid legacy point','Unknown',1000,'inf','Submitted','Low','complete')"""
        )
        db.commit()
    login(client, "central@analytics.test")
    result = client.get("/api/admin/heatmap").get_json()["data"]
    assert result == [
        {"latitude": 12.84, "longitude": 80.15, "weight": 1, "department_id": 1, "priority": "High", "status": "Assigned"},
        {"latitude": -89.9, "longitude": -179.9, "weight": 1, "department_id": None, "priority": "Medium", "status": "Under Review"},
    ]
    assert all(set(point) == {"latitude", "longitude", "weight", "department_id", "priority", "status"} for point in result)
    assert "citizen" not in str(result).lower()
    assert "description" not in str(result).lower()
    assert "email" not in str(result).lower()


class ClusterTestDouble:
    """Artificial deterministic cluster output for validator tests only."""

    def __init__(self, result):
        self.result = result

    def analyze_complaint(self, complaint, historical_complaints):
        return {"predicted_department": None, "confidence": None, "requires_review": True}

    def cluster_complaints(self, complaints):
        return self.result


def set_cluster_double(app, result):
    app.config["AI_ENABLED"] = True
    app.extensions["civicpulse_ai_adapter"] = AIAdapter(
        enabled=True, engine_factory=lambda: ClusterTestDouble(result)
    )


def valid_cluster():
    return [{
        "cluster_id": "CL-TEST-1",
        "label": "Test double cluster",
        "department_name": "Water Supply",
        "complaint_count": 2,
        "highest_priority": "High",
        "latitude": 12.85,
        "longitude": 80.15,
        "complaint_ids": ["CP-C1", "CP-C2"],
    }]


def add_cluster_members(app):
    insert_complaint(app, "CP-C1", department_id=1, priority="Medium", latitude=12.84, longitude=80.14)
    insert_complaint(app, "CP-C2", department_id=1, priority="High", latitude=12.86, longitude=80.16)


def test_cluster_output_is_validated_against_actual_membership(app, client):
    add_cluster_members(app)
    set_cluster_double(app, valid_cluster())
    login(client, "central@analytics.test")
    response = client.get("/api/admin/clusters")
    assert response.status_code == 200
    assert response.headers["X-CivicPulse-Clustering-Available"] == "true"
    assert response.get_json() == {"success": True, "data": valid_cluster()}


def test_disabled_or_unavailable_cluster_engine_returns_empty_array_with_indicator(client):
    login(client, "central@analytics.test")
    response = client.get("/api/admin/clusters")
    assert response.status_code == 200
    assert response.get_json() == {"success": True, "data": []}
    assert response.headers["X-CivicPulse-Clustering-Available"] == "false"


@pytest.mark.parametrize("mutate", [
    lambda cluster: cluster.update(complaint_count=3),
    lambda cluster: cluster.update(complaint_ids=["CP-C1", "CP-GHOST"]),
    lambda cluster: cluster.update(complaint_ids=["CP-C1", "CP-C1"]),
    lambda cluster: cluster.update(highest_priority="Urgent"),
    lambda cluster: cluster.update(highest_priority="Low"),
    lambda cluster: cluster.update(latitude=100),
    lambda cluster: cluster.update(longitude=float("nan")),
    lambda cluster: cluster.update(department_name="Police"),
    lambda cluster: cluster.update(label=""),
])
def test_invalid_cluster_outputs_return_empty_and_unavailable(app, client, mutate):
    add_cluster_members(app)
    cluster = valid_cluster()[0]
    mutate(cluster)
    set_cluster_double(app, [cluster])
    login(client, "central@analytics.test")
    response = client.get("/api/admin/clusters")
    assert response.get_json() == {"success": True, "data": []}
    assert response.headers["X-CivicPulse-Clustering-Available"] == "false"


def test_non_list_cluster_response_and_duplicate_cluster_ids_are_rejected(app, client):
    add_cluster_members(app)
    for output in ({"clusters": valid_cluster()}, valid_cluster() * 2):
        set_cluster_double(app, output)
        login(client, "central@analytics.test")
        response = client.get("/api/admin/clusters")
        assert response.get_json()["data"] == []
        assert response.headers["X-CivicPulse-Clustering-Available"] == "false"


@pytest.mark.parametrize("endpoint", [
    "/api/admin/analytics", "/api/admin/heatmap", "/api/admin/clusters",
])
def test_analytics_endpoints_require_central_admin(client, endpoint):
    assert client.get(endpoint).status_code == 401
    login(client, "citizen@analytics.test")
    assert client.get(endpoint).status_code == 403
    login(client, "water@analytics.test")
    assert client.get(endpoint).status_code == 403
