"""Registration and session authentication endpoints."""

import re
import sqlite3

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from backend.database import get_db
from backend.services.auth import load_current_user, public_user


bp = Blueprint("auth", __name__, url_prefix="/api/auth")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _json_object():
    value = request.get_json(silent=True)
    return value if isinstance(value, dict) else None


def _validated_identity(data, include_password=True):
    if data is None:
        return None, ("A JSON object is required.", 400)
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
        return None, ("Name must contain 1 to 120 characters.", 400)
    if not isinstance(email, str) or len(email) > 254 or not EMAIL_RE.fullmatch(email.strip()):
        return None, ("A valid email address is required.", 400)
    if include_password and (not isinstance(password, str) or len(password) < 8 or len(password) > 256):
        return None, ("Password must contain 8 to 256 characters.", 400)
    return {
        "name": name.strip(),
        "email": email.strip().lower(),
        "password": password,
    }, None


@bp.post("/register")
def register():
    data = _json_object()
    identity, error = _validated_identity(data)
    if error:
        return jsonify({"success": False, "message": error[0]}), error[1]

    # Public registration always creates a citizen. Role and department fields
    # supplied by a client are intentionally ignored.
    db = get_db()
    try:
        cursor = db.execute(
            "INSERT INTO users (name, email, password_hash, role, department_id) "
            "VALUES (?, ?, ?, 'citizen', NULL)",
            (identity["name"], identity["email"], generate_password_hash(identity["password"])),
        )
        db.commit()
    except sqlite3.IntegrityError as exc:
        db.rollback()
        if "UNIQUE constraint failed: users.email" in str(exc):
            return jsonify({"success": False, "message": "An account with this email already exists."}), 409
        raise

    user = db.execute(
        "SELECT id, name, email, role, department_id, NULL AS department_name FROM users WHERE id = ?",
        (cursor.lastrowid,),
    ).fetchone()
    return jsonify({"success": True, "data": public_user(user)}), 201


@bp.post("/login")
def login():
    data = _json_object()
    if data is None or not isinstance(data.get("email"), str) or not isinstance(data.get("password"), str):
        return jsonify({"success": False, "message": "Email and password are required."}), 400
    email = data["email"].strip().lower()
    if len(email) > 254 or not EMAIL_RE.fullmatch(email) or len(data["password"]) > 256:
        return jsonify({"success": False, "message": "Invalid email or password."}), 401

    row = get_db().execute(
        "SELECT id, password_hash FROM users WHERE email = ?", (email,)
    ).fetchone()
    if row is None or not check_password_hash(row["password_hash"], data["password"]):
        return jsonify({"success": False, "message": "Invalid email or password."}), 401

    session.clear()
    session["user_id"] = row["id"]
    session.permanent = True
    user = load_current_user()
    return jsonify({"success": True, "data": public_user(user)}), 200


@bp.post("/logout")
def logout():
    # The frontend sends no body; an empty body and an empty JSON object are valid.
    session.clear()
    return jsonify({"success": True, "data": None}), 200


@bp.get("/me")
def me():
    user = load_current_user()
    if user is None:
        return jsonify({"success": False, "message": "Authentication required."}), 401
    return jsonify({"success": True, "data": public_user(user)}), 200
