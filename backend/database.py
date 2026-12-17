"""SQLite connection and initialisation helpers for CivicPulse AI."""

import sqlite3
from pathlib import Path

from flask import current_app, g


DEPARTMENTS = (
    (1, "Water Supply"),
    (2, "Roads"),
    (3, "Electricity"),
    (4, "Sanitation"),
    (5, "Health"),
    (6, "Police"),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('citizen', 'central_admin', 'department_admin')),
    department_id INTEGER REFERENCES departments(id) ON UPDATE RESTRICT ON DELETE RESTRICT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK ((role = 'department_admin' AND department_id IS NOT NULL)
        OR (role IN ('citizen', 'central_admin') AND department_id IS NULL))
);

CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT NOT NULL UNIQUE,
    citizen_id INTEGER NOT NULL REFERENCES users(id) ON UPDATE RESTRICT ON DELETE RESTRICT,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT NOT NULL CHECK (length(trim(description)) > 0),
    location_name TEXT NOT NULL CHECK (length(trim(location_name)) > 0),
    latitude REAL,
    longitude REAL,
    predicted_department TEXT,
    department_id INTEGER REFERENCES departments(id) ON UPDATE RESTRICT ON DELETE RESTRICT,
    confidence REAL CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    requires_review INTEGER NOT NULL DEFAULT 1 CHECK (requires_review IN (0, 1)),
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK (priority IN ('Low', 'Medium', 'High', 'Critical')),
    urgency_reason TEXT,
    summary TEXT,
    status TEXT NOT NULL DEFAULT 'Submitted'
        CHECK (status IN ('Submitted', 'Under Review', 'Assigned', 'In Progress', 'Resolved')),
    review_reason TEXT,
    detected_language TEXT NOT NULL DEFAULT 'und',
    language_hint TEXT,
    detected_script TEXT NOT NULL DEFAULT 'Unknown',
    language_detection_status TEXT NOT NULL DEFAULT 'not_assessed',
    processed_title TEXT,
    processed_description TEXT,
    translation_status TEXT NOT NULL DEFAULT 'not_assessed',
    translation_provider TEXT,
    translation_failure_category TEXT,
    analysis_state TEXT NOT NULL DEFAULT 'complete'
        CHECK (analysis_state IN ('pending', 'complete', 'unavailable')),
    resolution_remarks TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK ((latitude IS NULL AND longitude IS NULL)
        OR (latitude IS NOT NULL AND longitude IS NOT NULL
            AND latitude >= -90 AND latitude <= 90
            AND longitude >= -180 AND longitude <= 180))
);

CREATE TABLE IF NOT EXISTS status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL REFERENCES complaints(id) ON UPDATE RESTRICT ON DELETE RESTRICT,
    status TEXT NOT NULL CHECK (status IN ('Submitted', 'Under Review', 'Assigned', 'In Progress', 'Resolved')),
    remarks TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS duplicate_matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL REFERENCES complaints(id) ON UPDATE RESTRICT ON DELETE RESTRICT,
    related_complaint_id INTEGER NOT NULL REFERENCES complaints(id) ON UPDATE RESTRICT ON DELETE RESTRICT,
    similarity REAL NOT NULL CHECK (similarity >= 0 AND similarity <= 1),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (complaint_id, related_complaint_id),
    CHECK (complaint_id <> related_complaint_id)
);

CREATE INDEX IF NOT EXISTS idx_users_department_role ON users(department_id, role);
CREATE INDEX IF NOT EXISTS idx_complaints_citizen_created ON complaints(citizen_id, created_at);
CREATE INDEX IF NOT EXISTS idx_complaints_department_status ON complaints(department_id, status);
CREATE INDEX IF NOT EXISTS idx_complaints_status_priority ON complaints(status, priority);
CREATE INDEX IF NOT EXISTS idx_complaints_created ON complaints(created_at);
CREATE INDEX IF NOT EXISTS idx_status_history_complaint_created ON status_history(complaint_id, created_at);
CREATE INDEX IF NOT EXISTS idx_duplicate_matches_complaint ON duplicate_matches(complaint_id);
"""


def get_db():
    """Return the request-scoped connection, opening it on first use."""
    if "db" not in g:
        database_path = current_app.config["DATABASE"]
        if database_path != ":memory:":
            Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    """Create the schema and seed the approved departments idempotently."""
    db = get_db()
    db.executescript(SCHEMA)
    _ensure_column(
        db, "complaints", "requires_review",
        "INTEGER NOT NULL DEFAULT 1 CHECK (requires_review IN (0, 1))",
    )
    _ensure_column(
        db, "complaints", "analysis_state",
        "TEXT NOT NULL DEFAULT 'complete' CHECK (analysis_state IN ('pending', 'complete', 'unavailable'))",
    )
    _ensure_column(db, "complaints", "detected_language", "TEXT NOT NULL DEFAULT 'und'")
    _ensure_column(db, "complaints", "language_hint", "TEXT")
    _ensure_column(db, "complaints", "detected_script", "TEXT NOT NULL DEFAULT 'Unknown'")
    _ensure_column(db, "complaints", "language_detection_status", "TEXT NOT NULL DEFAULT 'not_assessed'")
    _ensure_column(db, "complaints", "processed_title", "TEXT")
    _ensure_column(db, "complaints", "processed_description", "TEXT")
    _ensure_column(db, "complaints", "translation_status", "TEXT NOT NULL DEFAULT 'not_assessed'")
    _ensure_column(db, "complaints", "translation_provider", "TEXT")
    _ensure_column(db, "complaints", "translation_failure_category", "TEXT")
    db.execute(
        "CREATE INDEX IF NOT EXISTS idx_complaints_analysis_state ON complaints(analysis_state, created_at)"
    )
    db.executemany(
        "INSERT OR IGNORE INTO departments (id, name) VALUES (?, ?)",
        DEPARTMENTS,
    )
    db.commit()


def _ensure_column(db, table, column, definition):
    columns = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def recover_stale_analysis(max_age_minutes=5):
    """Move abandoned pending analyses to human review during app startup."""
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    stale = db.execute(
        """SELECT id FROM complaints
           WHERE analysis_state = 'pending' AND status = 'Submitted'
             AND created_at < strftime('%Y-%m-%dT%H:%M:%fZ', 'now', ?)""",
        (f"-{int(max_age_minutes)} minutes",),
    ).fetchall()
    for row in stale:
        cursor = db.execute(
            """UPDATE complaints
               SET status = 'Under Review', requires_review = 1,
                   analysis_state = 'unavailable',
                   review_reason = 'AI processing was interrupted; human review is required.',
                   urgency_reason = 'Provisional Medium priority; urgency assessment is unavailable pending human review.',
                   updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
               WHERE id = ? AND analysis_state = 'pending' AND status = 'Submitted'""",
            (row["id"],),
        )
        if cursor.rowcount:
            db.execute(
                "INSERT INTO status_history (complaint_id, status, remarks) VALUES (?, ?, ?)",
                (row["id"], "Under Review", "AI processing was interrupted; sent for human review."),
            )
    db.commit()


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
        recover_stale_analysis()
