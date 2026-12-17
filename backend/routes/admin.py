"""Central-administrator department account management endpoints."""

import re
import sqlite3

from flask import Blueprint, jsonify, request
from werkzeug.security import generate_password_hash

from backend.database import get_db
from backend.services.auth import public_user, roles_required


bp = Blueprint("admin_accounts", __name__, url_prefix="/api/admin")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


@bp.post("/department-users")
@roles_required("central_admin")
def create_department_user():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "A JSON object is required."}), 400
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    department_id = data.get("department_id")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
        return jsonify({"success": False, "message": "Name must contain 1 to 120 characters."}), 400
    if not isinstance(email, str) or len(email) > 254 or not EMAIL_RE.fullmatch(email.strip()):
        return jsonify({"success": False, "message": "A valid email address is required."}), 400
    if not isinstance(password, str) or len(password) < 8 or len(password) > 256:
        return jsonify({"success": False, "message": "Password must contain 8 to 256 characters."}), 400
    if isinstance(department_id, bool) or not isinstance(department_id, int):
        return jsonify({"success": False, "message": "A valid department_id is required."}), 400

    db = get_db()
    department = db.execute("SELECT id FROM departments WHERE id = ?", (department_id,)).fetchone()
    if department is None:
        return jsonify({"success": False, "message": "Department not found."}), 400
    try:
        cursor = db.execute(
            "INSERT INTO users (name, email, password_hash, role, department_id) "
            "VALUES (?, ?, ?, 'department_admin', ?)",
            (name.strip(), email.strip().lower(), generate_password_hash(password), department_id),
        )
        db.commit()
    except sqlite3.IntegrityError as exc:
        db.rollback()
        if "UNIQUE constraint failed: users.email" in str(exc):
            return jsonify({"success": False, "message": "An account with this email already exists."}), 409
        raise

    user = db.execute(
        """SELECT u.id, u.name, u.email, u.role, u.department_id,
                  d.name AS department_name
           FROM users u JOIN departments d ON d.id = u.department_id WHERE u.id = ?""",
        (cursor.lastrowid,),
    ).fetchone()
    return jsonify({"success": True, "data": public_user(user)}), 201


@bp.get("/department-users")
@roles_required("central_admin")
def list_department_users():
    rows = get_db().execute(
        """SELECT u.id, u.name, u.email, u.role, u.department_id,
                  d.name AS department_name
           FROM users u JOIN departments d ON d.id = u.department_id
           WHERE u.role = 'department_admin' ORDER BY u.id"""
    ).fetchall()
    return jsonify({"success": True, "data": [public_user(row) for row in rows]}), 200
