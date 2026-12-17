"""Persistence, analysis finalisation, and role-aware complaint serialization."""

import math
import uuid

from backend.database import get_db
from backend.services.ai_adapter import AIAdapter, get_ai_adapter
from backend.services.multilingual import preprocess_complaint


def create_pending_complaint(citizen_id, payload):
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    try:
        placeholder = f"CP-PENDING-{uuid.uuid4().hex}"
        cursor = db.execute(
            """INSERT INTO complaints
               (complaint_id, citizen_id, title, description, location_name,
                latitude, longitude, priority, status, requires_review,
                review_reason, analysis_state, language_hint)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'Medium', 'Submitted', 1, ?, 'pending', ?)""",
            (
                placeholder, citizen_id, payload["title"], payload["description"],
                payload["location_name"], payload["latitude"], payload["longitude"],
                "AI analysis pending; interrupted analysis will be recovered to human review.",
                payload.get("language_hint"),
            ),
        )
        complaint_pk = cursor.lastrowid
        complaint_id = f"CP-{complaint_pk:04d}"
        db.execute("UPDATE complaints SET complaint_id = ? WHERE id = ?", (complaint_id, complaint_pk))
        db.execute(
            "INSERT INTO status_history (complaint_id, status, remarks) VALUES (?, 'Submitted', 'Complaint received')",
            (complaint_pk,),
        )
        db.commit()
        return complaint_pk
    except Exception:
        db.rollback()
        raise


def _historical_complaints(exclude_pk):
    rows = get_db().execute(
        """SELECT complaint_id, title, description, processed_title, processed_description,
                  detected_language, location_name, latitude,
                  longitude, department_id, status, created_at
           FROM complaints WHERE id <> ? ORDER BY id""",
        (exclude_pk,),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        # Legacy/failed translations are not suitable cross-language text.
        if item["detected_language"] == "en":
            item["processed_title"] = item["processed_title"] or item["title"]
            item["processed_description"] = item["processed_description"] or item["description"]
        result.append(item)
    return result


def analyze_and_finalize(complaint_pk):
    db = get_db()
    complaint = db.execute(
        "SELECT * FROM complaints WHERE id = ?", (complaint_pk,)
    ).fetchone()
    if complaint is None or complaint["analysis_state"] != "pending":
        return

    payload = {
        "complaint_id": complaint["complaint_id"],
        "title": complaint["title"],
        "description": complaint["description"],
        "location_name": complaint["location_name"],
        "latitude": complaint["latitude"],
        "longitude": complaint["longitude"],
    }
    historical = _historical_complaints(complaint_pk)
    multilingual = preprocess_complaint(
        payload["title"], payload["description"], complaint["language_hint"]
    )
    if multilingual["ready_for_ai"]:
        analysis_payload = {
            **payload,
            "title": multilingual["processed_title"],
            "description": multilingual["processed_description"],
            "processed_title": multilingual["processed_title"],
            "processed_description": multilingual["processed_description"],
        }
        result = get_ai_adapter().analyze(analysis_payload, historical)
    else:
        result = AIAdapter.fallback(
            "Complaint language could not be safely processed; human review is required."
        )

    assigned_department_id = None
    should_assign = (
        result["available"] and not result["requires_review"]
        and result["predicted_department"] is not None
        and result["confidence"] is not None
    )
    if should_assign:
        department = db.execute(
            "SELECT id FROM departments WHERE name = ?",
            (result["predicted_department"],),
        ).fetchone()
        if department is None:
            result = AIAdapter.fallback(
                "AI department could not be mapped to an available department; human review is required."
            )
            should_assign = False
        else:
            assigned_department_id = department["id"]

    final_status = "Assigned" if should_assign else "Under Review"
    history_remark = (
        f"Assigned to {result['predicted_department']} by AI routing."
        if should_assign
        else (result.get("review_reason") or "AI analysis requires human review.")
    )
    analysis_state = "complete" if result["available"] else "unavailable"

    db.execute("BEGIN IMMEDIATE")
    try:
        cursor = db.execute(
        """UPDATE complaints
               SET predicted_department = ?, department_id = ?, confidence = ?,
                   requires_review = ?, priority = ?, urgency_reason = ?, summary = ?,
                   status = ?, review_reason = ?, analysis_state = ?,
                   detected_language = ?, detected_script = ?, language_detection_status = ?,
                   processed_title = ?, processed_description = ?, translation_status = ?,
                   translation_provider = ?, translation_failure_category = ?,
                   updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
               WHERE id = ? AND status = 'Submitted' AND analysis_state = 'pending'""",
            (
                result.get("predicted_department"), assigned_department_id,
                result.get("confidence"), int(not should_assign), result["priority"],
                result.get("urgency_reason"), result.get("summary"), final_status,
                result.get("review_reason") if not should_assign else None,
                analysis_state, multilingual["detected_language"], multilingual["detected_script"],
                multilingual["language_detection_status"], multilingual["processed_title"],
                multilingual["processed_description"], multilingual["translation_status"],
                multilingual["translation_provider"], multilingual["translation_failure_category"],
                complaint_pk,
            ),
        )
        if cursor.rowcount:
            db.execute(
                "INSERT INTO status_history (complaint_id, status, remarks) VALUES (?, ?, ?)",
                (complaint_pk, final_status, history_remark),
            )
            if result["available"]:
                _persist_duplicate_matches(db, complaint_pk, result.get("duplicate_matches"), historical)
        db.commit()
    except Exception:
        db.rollback()
        raise


def _persist_duplicate_matches(db, complaint_pk, matches, historical):
    if not isinstance(matches, list):
        return
    valid_ids = {item["complaint_id"] for item in historical}
    for match in matches:
        if not isinstance(match, dict):
            continue
        related_id = match.get("complaint_id")
        similarity = match.get("similarity")
        if (
            not isinstance(related_id, str) or related_id not in valid_ids
            or not isinstance(similarity, (int, float))
            or isinstance(similarity, bool)
            or not math.isfinite(similarity)
            or not 0 <= similarity <= 1
        ):
            continue
        related = db.execute(
            "SELECT id FROM complaints WHERE complaint_id = ?", (related_id,)
        ).fetchone()
        if related is not None and related["id"] != complaint_pk:
            db.execute(
                "INSERT OR IGNORE INTO duplicate_matches (complaint_id, related_complaint_id, similarity) VALUES (?, ?, ?)",
                (complaint_pk, related["id"], float(similarity)),
            )


def _history_for(row, role):
    history = get_db().execute(
        "SELECT status, remarks, created_at FROM status_history WHERE complaint_id = ? ORDER BY id",
        (row["id"],),
    ).fetchall()
    if role != "citizen":
        return [dict(item) for item in history]
    safe_remarks = {
        "Submitted": "Complaint received.",
        "Under Review": "Your complaint is under review.",
        "Assigned": "Your complaint has been assigned.",
        "In Progress": "Your complaint is being addressed.",
    }
    return [
        {
            "status": item["status"],
            "remarks": row["resolution_remarks"] if item["status"] == "Resolved" else safe_remarks.get(item["status"], "Status updated."),
            "created_at": item["created_at"],
        }
        for item in history
    ]


def serialize_complaint(row, user):
    role = user["role"]
    result = {
        "complaint_id": row["complaint_id"],
        "title": row["title"],
        "description": row["description"],
        "location_name": row["location_name"],
        "latitude": row["latitude"],
        "longitude": row["longitude"],
        "department_id": row["department_id"],
        "department_name": row["department_name"],
        "status": row["status"],
        "resolution_remarks": row["resolution_remarks"],
        "status_history": _history_for(row, role),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
    if role == "citizen":
        result.update({
            "detected_language": row["detected_language"],
            "translation_status": row["translation_status"],
        })
        return result

    result.update({
        "predicted_department": row["predicted_department"],
        "confidence": row["confidence"],
        "requires_review": bool(row["requires_review"]),
        "priority": row["priority"],
        "urgency_reason": row["urgency_reason"],
        "summary": row["summary"],
        "review_reason": row["review_reason"],
        "duplicate_matches": [],
        "detected_language": row["detected_language"],
        "detected_script": row["detected_script"],
        "language_detection_status": row["language_detection_status"],
        "processed_title": row["processed_title"],
        "processed_description": row["processed_description"],
        "translation_status": row["translation_status"],
        "translation_provider": row["translation_provider"],
        "translation_failure_category": row["translation_failure_category"],
    })
    duplicate_query = """SELECT related.complaint_id, related.title, dm.similarity,
                                related.department_id
                         FROM duplicate_matches dm
                         JOIN complaints related ON related.id = dm.related_complaint_id
                         WHERE dm.complaint_id = ? ORDER BY dm.id"""
    duplicates = get_db().execute(duplicate_query, (row["id"],)).fetchall()
    result["duplicate_matches"] = [
        {"complaint_id": item["complaint_id"], "title": item["title"], "similarity": item["similarity"]}
        for item in duplicates
        if role == "central_admin" or item["department_id"] == user["department_id"]
    ]
    return result


def get_complaint_row(complaint_id):
    return get_db().execute(
        """SELECT c.*, d.name AS department_name
           FROM complaints c LEFT JOIN departments d ON d.id = c.department_id
           WHERE c.complaint_id = ?""",
        (complaint_id,),
    ).fetchone()


def list_complaints(where="1 = 1", params=()):
    return get_db().execute(
        f"""SELECT c.*, d.name AS department_name
            FROM complaints c LEFT JOIN departments d ON d.id = c.department_id
            WHERE {where} ORDER BY c.created_at DESC, c.id DESC""",
        params,
    ).fetchall()
