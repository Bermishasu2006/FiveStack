"""Public department directory endpoint."""

from flask import Blueprint, jsonify

from backend.database import get_db


bp = Blueprint("departments", __name__, url_prefix="/api/departments")


@bp.get("")
def list_departments():
    rows = get_db().execute("SELECT id, name FROM departments ORDER BY id").fetchall()
    return jsonify({"success": True, "data": [dict(row) for row in rows]}), 200
