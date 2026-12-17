import pytest
from werkzeug.security import check_password_hash, generate_password_hash

from backend.app import create_app
from backend.cli import create_central_admin
from backend.database import get_db


TRUSTED_ORIGIN = "http://localhost:5173"
HEADERS = {"Origin": TRUSTED_ORIGIN}


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-session-secret",
        "DATABASE": str(tmp_path / "auth-test.sqlite"),
        "TRUSTED_ORIGINS": (TRUSTED_ORIGIN,),
    })
    with app.app_context():
        create_central_admin("Central Admin", "central@example.test", "CentralPass123!")
        get_db().execute(
            "INSERT INTO users (name,email,password_hash,role,department_id) VALUES (?, ?, ?, ?, ?)",
            ("Water Officer", "water@example.test", generate_password_hash("WaterPass123!"), "department_admin", 1),
        )
        get_db().commit()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, **overrides):
    payload = {"name": "Citizen One", "email": "citizen@example.test", "password": "CitizenPass123!"}
    payload.update(overrides)
    return client.post("/api/auth/register", json=payload, headers=HEADERS)


def login(client, email="central@example.test", password="CentralPass123!"):
    return client.post("/api/auth/login", json={"email": email, "password": password}, headers=HEADERS)


def test_register_hashes_password_and_returns_only_public_user_fields(client, app):
    response = register(client, role="central_admin", department_id=1)
    assert response.status_code == 201
    user = response.get_json()["data"]
    assert user == {
        "id": 3,
        "name": "Citizen One",
        "email": "citizen@example.test",
        "role": "citizen",
        "department_id": None,
        "department_name": None,
    }
    assert "password" not in response.get_data(as_text=True).lower()
    assert "password_hash" not in response.get_data(as_text=True)
    with app.app_context():
        stored = get_db().execute("SELECT password_hash, role FROM users WHERE id = ?", (user["id"],)).fetchone()
        assert stored["role"] == "citizen"
        assert stored["password_hash"] != "CitizenPass123!"
        assert check_password_hash(stored["password_hash"], "CitizenPass123!")


def test_registration_validation_duplicate_and_generic_login_failure(client):
    assert register(client, name=" ").status_code == 400
    assert register(client, email="not-an-email").status_code == 400
    assert register(client, email="x' OR 1=1 --").status_code == 400
    assert register(client, password="short").status_code == 400
    assert register(client).status_code == 201
    duplicate = register(client)
    assert duplicate.status_code == 409
    bad_login = login(client, "missing@example.test", "wrong")
    assert bad_login.status_code == 401
    assert bad_login.get_json() == {"success": False, "message": "Invalid email or password."}


def test_login_persists_session_and_me_returns_database_role(client, app):
    response = login(client)
    assert response.status_code == 200
    assert "Expires=" in response.headers.get("Set-Cookie", "")
    assert app.config["PERMANENT_SESSION_LIFETIME"].total_seconds() == 8 * 60 * 60
    assert response.get_json()["data"]["role"] == "central_admin"
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["data"]["email"] == "central@example.test"
    assert me.get_json()["data"]["department_id"] is None
    with client.session_transaction() as stored_session:
        assert stored_session.permanent is True


def test_logout_accepts_empty_body_and_clears_session(client):
    assert login(client).status_code == 200
    logout = client.post("/api/auth/logout", headers=HEADERS)
    assert logout.status_code == 200
    assert logout.get_json() == {"success": True, "data": None}
    assert client.get("/api/auth/me").status_code == 401


def test_authenticated_identity_and_role_are_reloaded_from_database(client, app):
    assert login(client).status_code == 200
    with app.app_context():
        get_db().execute("UPDATE users SET role = 'citizen' WHERE email = ?", ("central@example.test",))
        get_db().commit()
    response = client.get("/api/admin/department-users")
    assert response.status_code == 403


def test_department_list_is_public_and_returns_seeded_departments(client):
    response = client.get("/api/departments")
    assert response.status_code == 200
    assert [item["name"] for item in response.get_json()["data"]] == [
        "Water Supply", "Roads", "Electricity", "Sanitation", "Health", "Police",
    ]


@pytest.mark.parametrize("credentials", [
    ("citizen@example.test", "CitizenPass123!"),
    ("water@example.test", "WaterPass123!"),
])
def test_non_central_roles_cannot_manage_department_accounts(client, credentials):
    if credentials[0] == "citizen@example.test":
        assert register(client).status_code == 201
    assert login(client, *credentials).status_code == 200
    assert client.get("/api/admin/department-users").status_code == 403
    denied = client.post("/api/admin/department-users", json={
        "name": "New Officer", "email": "new@example.test", "password": "StrongPass123!", "department_id": 1,
    }, headers=HEADERS)
    assert denied.status_code == 403


def test_central_admin_creates_and_lists_department_admin_without_password_data(client, app):
    assert login(client).status_code == 200
    response = client.post("/api/admin/department-users", json={
        "name": "Road Officer", "email": "road@example.test", "password": "OfficerPass123!", "department_id": 2,
    }, headers=HEADERS)
    assert response.status_code == 201
    assert response.get_json()["data"] == {
        "id": 3, "name": "Road Officer", "email": "road@example.test",
        "role": "department_admin", "department_id": 2, "department_name": "Roads",
    }
    listed = client.get("/api/admin/department-users")
    assert listed.status_code == 200
    assert [u["email"] for u in listed.get_json()["data"]] == ["water@example.test", "road@example.test"]
    for response_text in (response.get_data(as_text=True), listed.get_data(as_text=True)):
        assert "password_hash" not in response_text
        assert "OfficerPass123!" not in response_text
    with app.app_context():
        row = get_db().execute("SELECT password_hash FROM users WHERE email = 'road@example.test'").fetchone()
        assert check_password_hash(row["password_hash"], "OfficerPass123!")


@pytest.mark.parametrize("payload", [
    {"name": "Officer", "email": "bad", "password": "GoodPassword123!", "department_id": 1},
    {"name": "Officer", "email": "ok@example.test", "password": "short", "department_id": 1},
    {"name": "Officer", "email": "ok@example.test", "password": "GoodPassword123!", "department_id": 999},
    {"name": "Officer", "email": "ok@example.test", "password": "GoodPassword123!", "department_id": True},
])
def test_department_admin_creation_validates_input(client, payload):
    assert login(client).status_code == 200
    response = client.post("/api/admin/department-users", json=payload, headers=HEADERS)
    assert response.status_code == 400


def test_department_admin_duplicate_email_is_conflict(client):
    assert login(client).status_code == 200
    response = client.post("/api/admin/department-users", json={
        "name": "Duplicate", "email": "WATER@example.test", "password": "OfficerPass123!", "department_id": 2,
    }, headers=HEADERS)
    assert response.status_code == 409


def test_unauthenticated_admin_request_is_rejected(client):
    response = client.get("/api/admin/department-users")
    assert response.status_code == 401
    assert response.get_json()["success"] is False


def test_cross_origin_and_missing_origin_state_changes_are_rejected(client):
    cross_origin = client.post("/api/auth/login", json={
        "email": "central@example.test", "password": "CentralPass123!",
    }, headers={"Origin": "https://attacker.example"})
    assert cross_origin.status_code == 403
    missing_origin = client.post("/api/auth/logout")
    assert missing_origin.status_code == 403
    malformed_origin = client.post("/api/auth/logout", headers={"Origin": "http://[invalid"})
    assert malformed_origin.status_code == 403
    prefix_attack = client.post(
        "/api/auth/logout", headers={"Referer": "http://localhost:5173.attacker.example/path"}
    )
    assert prefix_attack.status_code == 403
    assert client.get("/api/departments", headers={"Origin": "https://attacker.example"}).status_code == 200


def test_trusted_origin_and_referer_are_accepted_for_state_changes(client):
    assert register(client).status_code == 201
    # Browsers send Origin for Axios mutations; the Referer path is a safe fallback.
    response = client.post("/api/auth/logout", headers={"Referer": TRUSTED_ORIGIN + "/login"})
    assert response.status_code == 200


def test_login_and_registration_require_json_objects(client):
    assert client.post("/api/auth/register", data="[]", headers={**HEADERS, "Content-Type": "application/json"}).status_code == 400
    assert client.post("/api/auth/login", data="[]", headers={**HEADERS, "Content-Type": "application/json"}).status_code == 400


def test_oversized_json_request_returns_consistent_413_envelope(client, app):
    response = client.post(
        "/api/auth/login",
        data="x" * (app.config["MAX_CONTENT_LENGTH"] + 1),
        headers={**HEADERS, "Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.get_json()["success"] is False
    assert isinstance(response.get_json()["message"], str)


def test_interactive_cli_provisions_central_admin_without_echoing_password(app, monkeypatch, capsys):
    import backend.cli as cli

    answers = iter(["CLI Admin", "cli@example.test"])
    passwords = iter(["LongAdminPass123!", "LongAdminPass123!"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(passwords))
    monkeypatch.setattr(cli, "create_app", lambda: app)

    assert cli.main() == 0
    output = capsys.readouterr().out
    assert "Central administrator account created." in output
    assert "LongAdminPass123!" not in output
    with app.app_context():
        user = get_db().execute(
            "SELECT role, password_hash FROM users WHERE email = ?", ("cli@example.test",)
        ).fetchone()
        assert user["role"] == "central_admin"
        assert check_password_hash(user["password_hash"], "LongAdminPass123!")
