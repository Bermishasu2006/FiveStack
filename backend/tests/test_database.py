import sqlite3

import pytest

from backend.app import create_app
from backend.database import DEPARTMENTS, get_db, init_db


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-secret",
        "DATABASE": str(tmp_path / "civicpulse-test.sqlite"),
    })


def test_initialisation_seeds_six_departments_idempotently(app):
    with app.app_context():
        db = get_db()
        assert [tuple(row) for row in db.execute(
            "SELECT id, name FROM departments ORDER BY id"
        )] == list(DEPARTMENTS)
        init_db()
        assert db.execute("SELECT COUNT(*) FROM departments").fetchone()[0] == 6


def test_foreign_keys_are_enabled_and_enforced(app):
    with app.app_context():
        db = get_db()
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            db.execute(
                "INSERT INTO complaints (complaint_id, citizen_id, title, description, location_name) "
                "VALUES ('CP-1', 999, 'Title', 'Description', 'Location')"
            )


def test_unique_email_and_complaint_ids_are_enforced(app):
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            ("Citizen", "same@example.test", "hash", "citizen"),
        )
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            db.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                ("Citizen 2", "SAME@example.test", "hash", "citizen"),
            )
        user_id = db.execute("SELECT id FROM users").fetchone()[0]
        values = ("CP-1", user_id, "Title", "Description", "Location")
        db.execute(
            "INSERT INTO complaints (complaint_id, citizen_id, title, description, location_name) "
            "VALUES (?, ?, ?, ?, ?)", values,
        )
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            db.execute(
                "INSERT INTO complaints (complaint_id, citizen_id, title, description, location_name) "
                "VALUES (?, ?, ?, ?, ?)", values,
            )


@pytest.mark.parametrize("statement", [
    "INSERT INTO users (name,email,password_hash,role) VALUES ('A','a@x','h','superuser')",
    "INSERT INTO complaints (complaint_id,citizen_id,title,description,location_name,status) "
    "VALUES ('CP-x',1,'T','D','L','Closed')",
    "INSERT INTO complaints (complaint_id,citizen_id,title,description,location_name,priority) "
    "VALUES ('CP-x',1,'T','D','L','Urgent')",
])
def test_invalid_role_status_and_priority_are_rejected(app, statement):
    with app.app_context():
        with pytest.raises(sqlite3.IntegrityError):
            get_db().execute(statement)


def test_test_database_is_isolated_from_application_database(app, tmp_path):
    configured_path = app.config["DATABASE"]
    with app.app_context():
        assert get_db().execute("PRAGMA database_list").fetchone()[2] == configured_path
    assert str(tmp_path) in configured_path


def test_initialisation_migrates_a_batch1_complaints_table(tmp_path):
    legacy_path = tmp_path / "legacy.sqlite"
    connection = sqlite3.connect(legacy_path)
    connection.execute("""CREATE TABLE complaints (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        complaint_id TEXT NOT NULL UNIQUE,
        citizen_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        location_name TEXT NOT NULL,
        latitude REAL,
        longitude REAL,
        predicted_department TEXT,
        department_id INTEGER,
        confidence REAL,
        priority TEXT NOT NULL DEFAULT 'Medium',
        urgency_reason TEXT,
        summary TEXT,
        status TEXT NOT NULL DEFAULT 'Submitted',
        review_reason TEXT,
        resolution_remarks TEXT,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    )""")
    connection.execute(
        "INSERT INTO complaints (complaint_id,citizen_id,title,description,location_name) VALUES ('CP-LEGACY',1,'English leak','Pipe broken','Old Street')"
    )
    connection.commit()
    connection.close()

    migrated = create_app({
        "TESTING": True,
        "SECRET_KEY": "migration-test-secret",
        "DATABASE": str(legacy_path),
    })
    with migrated.app_context():
        columns = {row["name"] for row in get_db().execute("PRAGMA table_info(complaints)")}
        assert {"requires_review", "analysis_state", "detected_language", "processed_description", "translation_status"}.issubset(columns)
        row = get_db().execute("SELECT complaint_id,title,description,detected_language,translation_status FROM complaints").fetchone()
        assert tuple(row) == ("CP-LEGACY", "English leak", "Pipe broken", "und", "not_assessed")
        init_db()
        again = get_db().execute("SELECT complaint_id,title,description,detected_language FROM complaints").fetchone()
        assert tuple(again) == ("CP-LEGACY", "English leak", "Pipe broken", "und")
