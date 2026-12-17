"""Citizen complaint submission and role-scoped complaint workflow APIs."""

import math
import sqlite3

from flask import Blueprint, current_app, g, jsonify, request

from backend.database import get_db
from backend.services.auth import roles_required
from backend.services.complaints import (
    analyze_and_finalize,
    create_pending_complaint,
    get_complaint_row,
    list_complaints,
    serialize_complaint,
)


bp = Blueprint("complaints", __name__, url_prefix="/api/complaints")


def _error(message, status):
    return jsonify({"success": False, "message": message}), status


def _validate_submission():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, "A JSON object is required."
    title = data.get("title")
    description = data.get("description")
    location_name = data.get("location_name")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
        return None, "Title must contain 1 to 200 characters."
    if not isinstance(description, str) or not description.strip() or len(description.strip()) > 10000:
        return None, "Description must contain 1 to 10000 characters."
    if not isinstance(location_name, str) or not location_name.strip() or len(location_name.strip()) > 250:
        return None, "Location name must contain 1 to 250 characters."
    language_hint = data.get("complaint_language")
    if language_hint == "auto":
        language_hint = None
    if language_hint is not None and (
        not isinstance(language_hint, str) or language_hint not in {"en", "ta", "hi"}
    ):
        return None, "Complaint language must be en, ta, hi, or auto."

    latitude = data.get("latitude")
    longitude = data.get("longitude")
    if latitude is None and longitude is None:
        coordinates = (None, None)
    else:
        if (
            isinstance(latitude, bool) or not isinstance(latitude, (int, float))
            or isinstance(longitude, bool) or not isinstance(longitude, (int, float))
        ):
            return None, "Provide both latitude and longitude as finite numbers, or omit both."
        try:
            latitude = float(latitude)
            longitude = float(longitude)
        except (OverflowError, ValueError):
            return None, "Coordinates must be finite numbers."
        if not math.isfinite(latitude) or not math.isfinite(longitude):
            return None, "Coordinates must be finite numbers."
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            return None, "Coordinates are outside the valid latitude or longitude range."
        coordinates = (float(latitude), float(longitude))

    return {
        "title": title.strip(),
        "description": description,
        "location_name": location_name.strip(),
        "latitude": coordinates[0],
        "longitude": coordinates[1],
        "language_hint": language_hint,
    }, None


def _is_visible_to_user(row, user):
    if user["role"] == "central_admin":
        return True
    if user["role"] == "citizen":
        return row["citizen_id"] == user["id"]
    return row["department_id"] is not None and row["department_id"] == user["department_id"]


@bp.post("")
@roles_required("citizen")
def submit_complaint():
    payload, error = _validate_submission()
    if error:
        return _error(error, 400)
    db = get_db()
    try:
        complaint_pk = create_pending_complaint(g.current_user["id"], payload)
    except sqlite3.Error:
        current_app.logger.error("Could not persist submitted complaint.")
        return _error("Complaint could not be saved. Please try again.", 500)

    # The initial record and Submitted history are committed before model work.
    # Model failures are converted to an Under Review fallback by the adapter.
    try:
        analyze_and_finalize(complaint_pk)
    except Exception:
        current_app.logger.warning("Complaint analysis could not be finalized; recovery will send it to human review.")
        _fallback_pending_complaint(complaint_pk)

    row = get_complaint_row_by_pk(complaint_pk)
    return jsonify({"success": True, "data": serialize_complaint(row, g.current_user)}), 201


def get_complaint_row_by_pk(complaint_pk):
    return get_db().execute(
        "SELECT c.*, d.name AS department_name FROM complaints c "
        "LEFT JOIN departments d ON d.id = c.department_id WHERE c.id = ?",
        (complaint_pk,),
    ).fetchone()


def _fallback_pending_complaint(complaint_pk):
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    try:
        cursor = db.execute(
            """UPDATE complaints SET status = 'Under Review', requires_review = 1,
                   predicted_department = NULL, department_id = NULL, confidence = NULL,
                   priority = 'Medium',
                   urgency_reason = 'Provisional Medium priority; urgency assessment is unavailable pending human review.',
                   summary = NULL,
                   review_reason = 'AI analysis failed; human review is required.',
                   analysis_state = 'unavailable',
                   updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
               WHERE id = ? AND status = 'Submitted' AND analysis_state = 'pending'""",
            (complaint_pk,),
        )
        if cursor.rowcount:
            db.execute(
                "INSERT INTO status_history (complaint_id, status, remarks) VALUES (?, 'Under Review', ?)",
                (complaint_pk, "AI analysis failed; sent for human review."),
            )
        db.commit()
    except Exception:
        db.rollback()
        raise


@bp.get("/my")
@roles_required("citizen")
def my_complaints():
    rows = list_complaints("c.citizen_id = ?", (g.current_user["id"],))
    return jsonify({"success": True, "data": [serialize_complaint(row, g.current_user) for row in rows]}), 200


@bp.get("/<complaint_id>")
@roles_required("citizen", "central_admin", "department_admin")
def complaint_details(complaint_id):
    row = get_complaint_row(complaint_id)
    if row is None or not _is_visible_to_user(row, g.current_user):
        return _error("Complaint not found.", 404)
    return jsonify({"success": True, "data": serialize_complaint(row, g.current_user)}), 200


admin_bp = Blueprint("complaint_admin", __name__, url_prefix="/api/admin")
department_bp = Blueprint("complaint_department", __name__, url_prefix="/api/department")


@admin_bp.get("/complaints")
@roles_required("central_admin")
def all_complaints():
    rows = list_complaints()
    return jsonify({"success": True, "data": [serialize_complaint(row, g.current_user) for row in rows]}), 200


@admin_bp.get("/review-queue")
@roles_required("central_admin")
def review_queue():
    rows = list_complaints("c.status = 'Under Review'")
    return jsonify({"success": True, "data": [serialize_complaint(row, g.current_user) for row in rows]}), 200


@admin_bp.patch("/complaints/<complaint_id>/assign")
@roles_required("central_admin")
def assign_complaint(complaint_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("A JSON object is required.", 400)
    department_id = data.get("department_id")
    remarks = data.get("remarks")
    if isinstance(department_id, bool) or not isinstance(department_id, int):
        return _error("A valid department_id is required.", 400)
    if not isinstance(remarks, str) or not remarks.strip() or len(remarks.strip()) > 500:
        return _error("Assignment remarks must contain 1 to 500 characters.", 400)

    db = get_db()
    existing = get_complaint_row(complaint_id)
    if existing is None:
        return _error("Complaint not found.", 404)
    department = db.execute("SELECT id FROM departments WHERE id = ?", (department_id,)).fetchone()
    if department is None:
        return _error("Department not found.", 400)
    db.execute("BEGIN IMMEDIATE")
    try:
        cursor = db.execute(
            """UPDATE complaints SET department_id = ?, status = 'Assigned',
                   updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
               WHERE id = ? AND status = 'Under Review' AND department_id IS NULL""",
            (department_id, existing["id"]),
        )
        if cursor.rowcount != 1:
            db.rollback()
            return _error("Complaint is no longer eligible for assignment.", 409)
        db.execute(
            "INSERT INTO status_history (complaint_id, status, remarks) VALUES (?, 'Assigned', ?)",
            (existing["id"], remarks.strip()),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    updated = get_complaint_row(complaint_id)
    return jsonify({"success": True, "data": serialize_complaint(updated, g.current_user)}), 200


@department_bp.get("/complaints")
@roles_required("department_admin")
def department_complaints():
    rows = list_complaints("c.department_id = ?", (g.current_user["department_id"],))
    return jsonify({"success": True, "data": [serialize_complaint(row, g.current_user) for row in rows]}), 200


@department_bp.patch("/complaints/<complaint_id>/status")
@roles_required("department_admin")
def update_complaint_status(complaint_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("A JSON object is required.", 400)
    target_status = data.get("status")
    remarks = data.get("remarks", "")
    if target_status not in {"In Progress", "Resolved"}:
        return _error("Status must be In Progress or Resolved.", 400)
    if not isinstance(remarks, str) or len(remarks.strip()) > 500:
        return _error("Remarks must be 500 characters or fewer.", 400)
    if target_status == "Resolved" and not remarks.strip():
        return _error("Resolution remarks are required.", 400)

    expected_status = "Assigned" if target_status == "In Progress" else "In Progress"
    history_remarks = remarks.strip() or "Status updated by department administrator."
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    try:
        cursor = db.execute(
            """UPDATE complaints SET status = ?,
                   resolution_remarks = CASE WHEN ? = 'Resolved' THEN ? ELSE resolution_remarks END,
                   updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
               WHERE complaint_id = ? AND status = ? AND department_id = ?""",
            (
                target_status, target_status, remarks.strip(), complaint_id,
                expected_status, g.current_user["department_id"],
            ),
        )
        if cursor.rowcount != 1:
            db.rollback()
            row = get_complaint_row(complaint_id)
            if row is None or row["department_id"] != g.current_user["department_id"]:
                return _error("Complaint not found.", 404)
            return _error("Invalid or outdated complaint status transition.", 409)
        row = get_complaint_row(complaint_id)
        db.execute(
            "INSERT INTO status_history (complaint_id, status, remarks) VALUES (?, ?, ?)",
            (row["id"], target_status, history_remarks),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    updated = get_complaint_row(complaint_id)
    return jsonify({"success": True, "data": serialize_complaint(updated, g.current_user)}), 200
