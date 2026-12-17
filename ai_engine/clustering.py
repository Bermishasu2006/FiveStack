"""Conservative complete-link clustering of nearby, recent related complaints."""

import math
from datetime import datetime, timezone
from itertools import combinations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ai_engine.preprocessing import clean_text


TEXT_SIMILARITY_THRESHOLD = 0.55
MAX_DISTANCE_KM = 0.5
MAX_TIME_DIFFERENCE_HOURS = 72
PRIORITY_ORDER = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate the distance between two coordinates in kilometres."""
    from math import atan2, cos, radians, sin, sqrt

    earth_radius = 6371.0
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return earth_radius * 2 * atan2(sqrt(a), sqrt(1 - a))


def parse_timestamp(value):
    """Return a valid timestamp in UTC, or None for absent/malformed values."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _valid_coordinates(record):
    latitude, longitude = record.get("latitude"), record.get("longitude")
    if (
        isinstance(latitude, bool) or isinstance(longitude, bool)
        or not isinstance(latitude, (int, float))
        or not isinstance(longitude, (int, float))
    ):
        return None
    latitude, longitude = float(latitude), float(longitude)
    if (
        not math.isfinite(latitude) or not math.isfinite(longitude)
        or not -90 <= latitude <= 90 or not -180 <= longitude <= 180
    ):
        return None
    return latitude, longitude


def _department(record):
    return record.get("department_name") or record.get("department_id") or record.get("predicted_department")


def _compatible_departments(first, second):
    a, b = _department(first), _department(second)
    return a is None or b is None or a == b


def _pair_is_valid(first_index, second_index, records, similarity_matrix, timestamps, coordinates):
    first, second = records[first_index], records[second_index]
    if not _compatible_departments(first, second):
        return False
    if similarity_matrix[first_index][second_index] < TEXT_SIMILARITY_THRESHOLD:
        return False
    if haversine_distance(*coordinates[first_index], *coordinates[second_index]) > MAX_DISTANCE_KM:
        return False
    hours = abs((timestamps[first_index] - timestamps[second_index]).total_seconds()) / 3600
    return hours <= MAX_TIME_DIFFERENCE_HOURS


def cluster_complaints(complaints):
    """Group only known, unique complaints satisfying text, place, and time rules."""
    if not isinstance(complaints, (list, tuple)) or len(complaints) < 2:
        return []

    by_id = {}
    for item in complaints:
        if not isinstance(item, dict):
            continue
        complaint_id = item.get("complaint_id")
        if not isinstance(complaint_id, str) or not complaint_id.strip():
            continue
        if complaint_id in by_id:
            # Ambiguous duplicate identities must never yield fabricated clusters.
            return []
        if item.get("detected_language") not in {None, "en"} and not (
            item.get("processed_title") and item.get("processed_description")
        ):
            continue
        text = clean_text(
            item.get("processed_title") or item.get("title", ""),
            item.get("processed_description") or item.get("description", ""),
        )
        coordinates = _valid_coordinates(item)
        timestamp = parse_timestamp(item.get("created_at"))
        if not text or coordinates is None or timestamp is None:
            continue
        record = dict(item)
        record["complaint_id"] = complaint_id
        record["latitude"], record["longitude"] = coordinates
        by_id[complaint_id] = (record, text, coordinates, timestamp)

    if len(by_id) < 2:
        return []
    identifiers = sorted(by_id)
    records = [by_id[identifier][0] for identifier in identifiers]
    texts = [by_id[identifier][1] for identifier in identifiers]
    coordinates = [by_id[identifier][2] for identifier in identifiers]
    timestamps = [by_id[identifier][3] for identifier in identifiers]

    try:
        vectors = TfidfVectorizer(ngram_range=(1, 2)).fit_transform(texts)
    except ValueError:
        return []
    similarity_matrix = cosine_similarity(vectors)

    edges = [
        (float(similarity_matrix[i][j]), i, j)
        for i, j in combinations(range(len(records)), 2)
        if _pair_is_valid(i, j, records, similarity_matrix, timestamps, coordinates)
    ]

    groups = []
    for _, i, j in sorted(edges, key=lambda edge: (-edge[0], identifiers[edge[1]], identifiers[edge[2]])):
        group_i = next((group for group in groups if i in group), None)
        group_j = next((group for group in groups if j in group), None)
        if group_i is None and group_j is None:
            groups.append({i, j})
        elif group_i is not None and group_j is None:
            group_i.add(j)
        elif group_i is None and group_j is not None:
            group_j.add(i)
        elif group_i is not group_j:
            merged = group_i | group_j
            if all(
                _pair_is_valid(a, b, records, similarity_matrix, timestamps, coordinates)
                for a, b in combinations(sorted(merged), 2)
            ):
                groups.remove(group_i)
                groups.remove(group_j)
                groups.append(merged)

    groups = sorted(
        (sorted(group, key=lambda index: identifiers[index]) for group in groups if len(group) >= 2),
        key=lambda group: tuple(identifiers[index] for index in group),
    )
    result = []
    for number, group in enumerate(groups, start=1):
        members = [records[index] for index in group]
        priorities = [member.get("priority") for member in members if member.get("priority") in PRIORITY_ORDER]
        department_names = {
            member.get("department_name") for member in members
            if isinstance(member.get("department_name"), str) and member["department_name"].strip()
        }
        result.append({
            "cluster_id": f"CL-{number:03d}",
            "label": members[0].get("title") or "Related civic complaints",
            "department_name": next(iter(department_names)) if len(department_names) == 1 else None,
            "complaint_count": len(members),
            "highest_priority": max(priorities, key=PRIORITY_ORDER.get) if priorities else None,
            "latitude": sum(member["latitude"] for member in members) / len(members),
            "longitude": sum(member["longitude"] for member in members) / len(members),
            "complaint_ids": [member["complaint_id"] for member in members],
        })
    return result
