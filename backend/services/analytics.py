"""Database-backed analytics and validation for optional AI clusters."""

import math
from collections import Counter
from datetime import datetime, timedelta, timezone

from backend.database import get_db
from backend.services.ai_adapter import VALID_PRIORITIES, get_ai_adapter


STATUSES = ("Submitted", "Under Review", "Assigned", "In Progress", "Resolved")
PRIORITIES = ("Low", "Medium", "High", "Critical")
# Asia/Kolkata uses a fixed UTC+05:30 offset (no daylight-saving changes).
LOCAL_TZ = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")
PRIORITY_RANK = {"Low": 0, "Medium": 1, "High": 2, "Critical": 3}


def analytics_payload(now=None):
    """Aggregate actual complaint records, using Indian local calendar days."""
    db = get_db()
    complaints = db.execute(
        "SELECT department_id, status, priority, created_at FROM complaints"
    ).fetchall()
    departments = db.execute("SELECT id, name FROM departments ORDER BY id").fetchall()

    by_department = {row["id"]: {"department_id": row["id"], "department_name": row["name"], "count": 0} for row in departments}
    by_status = {status: 0 for status in STATUSES}
    by_priority = {priority: 0 for priority in PRIORITIES}
    pending_review = assigned = in_progress = resolved = urgent_unresolved = 0
    for complaint in complaints:
        if complaint["department_id"] in by_department:
            by_department[complaint["department_id"]]["count"] += 1
        if complaint["status"] in by_status:
            by_status[complaint["status"]] += 1
        if complaint["priority"] in by_priority:
            by_priority[complaint["priority"]] += 1
        pending_review += complaint["status"] == "Under Review"
        assigned += complaint["status"] == "Assigned"
        in_progress += complaint["status"] == "In Progress"
        resolved += complaint["status"] == "Resolved"
        urgent_unresolved += (
            complaint["priority"] in {"High", "Critical"}
            and complaint["status"] != "Resolved"
        )

    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    local_today = now.astimezone(LOCAL_TZ).date()
    trend_days = [local_today - timedelta(days=offset) for offset in range(6, -1, -1)]
    end_utc = now.astimezone(timezone.utc)
    trend_counts = Counter()
    for row in db.execute("SELECT created_at FROM complaints"):
        try:
            created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            created = created.astimezone(timezone.utc)
            local_day = created.astimezone(LOCAL_TZ).date()
            if trend_days[0] <= local_day <= local_today and created <= end_utc:
                trend_counts[local_day.isoformat()] += 1
        except (AttributeError, ValueError):
            continue

    return {
        "total_complaints": len(complaints),
        "pending_review": pending_review,
        "assigned": assigned,
        "in_progress": in_progress,
        "resolved": resolved,
        "urgent_unresolved": urgent_unresolved,
        "by_department": list(by_department.values()),
        "by_status": [{"status": status, "count": by_status[status]} for status in STATUSES],
        "by_priority": [{"priority": priority, "count": by_priority[priority]} for priority in PRIORITIES],
        "daily_trend": [
            {"date": day.isoformat(), "count": trend_counts[day.isoformat()]}
            for day in trend_days
        ],
    }


def heatmap_points():
    """Return only finite in-range coordinates already stored on complaints."""
    rows = get_db().execute(
        """SELECT latitude, longitude, department_id, priority, status
           FROM complaints WHERE latitude IS NOT NULL AND longitude IS NOT NULL
           ORDER BY id"""
    ).fetchall()
    points = []
    for row in rows:
        latitude, longitude = row["latitude"], row["longitude"]
        if (
            not isinstance(latitude, (int, float)) or isinstance(latitude, bool)
            or not isinstance(longitude, (int, float)) or isinstance(longitude, bool)
            or not math.isfinite(latitude) or not math.isfinite(longitude)
            or not -90 <= latitude <= 90 or not -180 <= longitude <= 180
        ):
            continue
        points.append({
            "latitude": float(latitude),
            "longitude": float(longitude),
            "weight": 1,
            "department_id": row["department_id"],
            "priority": row["priority"],
            "status": row["status"],
        })
    return points


def cluster_complaints():
    """Ask the optional model for clusters and validate against stored records.

    Returns (available, clusters). A functioning model returning no related
    clusters is distinguishable from unavailable clustering through `available`.
    """
    rows = get_db().execute(
        """SELECT c.complaint_id, c.title, c.description, c.processed_title,
                  c.processed_description, c.detected_language, c.location_name,
                  c.latitude, c.longitude, c.department_id, d.name AS department_name,
                  c.priority, c.status, c.created_at
           FROM complaints c LEFT JOIN departments d ON d.id = c.department_id
           ORDER BY c.id"""
    ).fetchall()
    records = [dict(row) for row in rows]
    available, raw_clusters = get_ai_adapter().cluster_complaints(records)
    if not available or not isinstance(raw_clusters, list):
        return False, []
    validated = validate_clusters(raw_clusters, records)
    if validated is None:
        return False, []
    return True, validated


def validate_clusters(raw_clusters, records):
    """Reject malformed, fabricated, or internally inconsistent cluster data."""
    by_id = {record["complaint_id"]: record for record in records}
    seen_cluster_ids = set()
    output = []
    for cluster in raw_clusters:
        if not isinstance(cluster, dict):
            return None
        cluster_id = cluster.get("cluster_id")
        label = cluster.get("label")
        department_name = cluster.get("department_name")
        complaint_ids = cluster.get("complaint_ids")
        count = cluster.get("complaint_count")
        highest_priority = cluster.get("highest_priority")
        latitude, longitude = cluster.get("latitude"), cluster.get("longitude")
        if (
            not isinstance(cluster_id, str) or not cluster_id.strip() or len(cluster_id) > 64
            or cluster_id in seen_cluster_ids
            or not isinstance(label, str) or not label.strip() or len(label) > 200
            or (department_name is not None and not isinstance(department_name, str))
            or not isinstance(complaint_ids, list) or len(complaint_ids) < 2
            or any(not isinstance(cid, str) for cid in complaint_ids)
            or len(set(complaint_ids)) != len(complaint_ids)
            or any(cid not in by_id for cid in complaint_ids)
            or isinstance(count, bool) or not isinstance(count, int) or count != len(complaint_ids)
            or not isinstance(highest_priority, str) or highest_priority not in VALID_PRIORITIES
        ):
            return None

        members = [by_id[cid] for cid in complaint_ids]
        expected_priority = max(
            (record["priority"] for record in members if record["priority"] in VALID_PRIORITIES),
            key=PRIORITY_RANK.get,
            default=None,
        )
        if expected_priority is None or highest_priority != expected_priority:
            return None
        member_departments = {record["department_name"] for record in members if record["department_name"]}
        if department_name is not None and department_name not in member_departments:
            return None
        if department_name is None and member_departments and len(member_departments) == 1:
            return None

        member_points = [
            (record["latitude"], record["longitude"])
            for record in members
            if isinstance(record["latitude"], (int, float))
            and isinstance(record["longitude"], (int, float))
            and math.isfinite(record["latitude"]) and math.isfinite(record["longitude"])
            and -90 <= record["latitude"] <= 90 and -180 <= record["longitude"] <= 180
        ]
        if (latitude is None) != (longitude is None):
            return None
        if member_points:
            expected_latitude = sum(point[0] for point in member_points) / len(member_points)
            expected_longitude = sum(point[1] for point in member_points) / len(member_points)
            if (
                isinstance(latitude, bool) or not isinstance(latitude, (int, float))
                or isinstance(longitude, bool) or not isinstance(longitude, (int, float))
            ):
                return None
            try:
                latitude = float(latitude)
                longitude = float(longitude)
            except (TypeError, ValueError, OverflowError):
                return None
            if (
                not math.isfinite(latitude) or not math.isfinite(longitude)
                or not -90 <= latitude <= 90 or not -180 <= longitude <= 180
                or abs(latitude - expected_latitude) > 1e-5
                or abs(longitude - expected_longitude) > 1e-5
            ):
                return None
        elif latitude is not None:
            if (
                isinstance(latitude, bool) or not isinstance(latitude, (int, float))
                or isinstance(longitude, bool) or not isinstance(longitude, (int, float))
            ):
                return None
            try:
                latitude = float(latitude)
                longitude = float(longitude)
            except (TypeError, ValueError, OverflowError):
                return None
            if (
                not math.isfinite(latitude) or not math.isfinite(longitude)
                or not -90 <= latitude <= 90 or not -180 <= longitude <= 180
            ):
                return None

        seen_cluster_ids.add(cluster_id)
        output.append({
            "cluster_id": cluster_id,
            "label": label.strip(),
            "department_name": department_name,
            "complaint_count": len(members),
            "highest_priority": highest_priority,
            "latitude": float(latitude) if latitude is not None else None,
            "longitude": float(longitude) if longitude is not None else None,
            "complaint_ids": complaint_ids,
        })
    return output
