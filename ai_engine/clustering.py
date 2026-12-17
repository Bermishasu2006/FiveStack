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
    """Calculate distance between two GPS coordinates in kilometres."""

    from math import radians, sin, cos, sqrt, atan2

    earth_radius = 6371.0

    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2

    return earth_radius * 2 * atan2(sqrt(a), sqrt(1 - a))


def parse_timestamp(value):
    """Parse ISO timestamps and normalise them to UTC."""

    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError):
        return None


def cluster_complaints(complaints):
    """
    Group complaints conservatively using text, location and time.

    Missing or invalid coordinates/timestamps are not treated
    as matching evidence.
    """

    if len(complaints) < 2:
        return []

    texts = [
        clean_text(item.get("title", ""), item.get("description", ""))
        for item in complaints
    ]

    if any(not text.strip() for text in texts):
        return []

    vectorizer = TfidfVectorizer(ngram_range=(1, 2))

    try:
        vectors = vectorizer.fit_transform(texts)
    except ValueError:
        return []

    similarity_matrix = cosine_similarity(vectors)

    valid = []

    for index, item in enumerate(complaints):
        try:
            lat = float(item["latitude"])
            lon = float(item["longitude"])

            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                continue

            timestamp = parse_timestamp(item.get("created_at"))

            if timestamp is None:
                continue

            valid.append(
                {
                    "index": index,
                    "latitude": lat,
                    "longitude": lon,
                    "timestamp": timestamp,
                }
            )

        except (KeyError, TypeError, ValueError):
            continue

    # Create candidate pairs satisfying all three conditions.
    edges = []

    for first, second in combinations(valid, 2):
        i = first["index"]
        j = second["index"]

        similarity = float(similarity_matrix[i][j])

        distance = haversine_distance(
            first["latitude"],
            first["longitude"],
            second["latitude"],
            second["longitude"],
        )

        time_difference = (
            abs((first["timestamp"] - second["timestamp"]).total_seconds()) / 3600
        )

        if (
            similarity >= TEXT_SIMILARITY_THRESHOLD
            and distance <= MAX_DISTANCE_KM
            and time_difference <= MAX_TIME_DIFFERENCE_HOURS
        ):
            edges.append((similarity, i, j))

    # Greedy complete-link grouping:
    # every pair in a group must satisfy the conditions.
    groups = []

    for similarity, i, j in sorted(edges, reverse=True):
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

            all_pairs_valid = all(
                similarity_matrix[a][b] >= TEXT_SIMILARITY_THRESHOLD
                and haversine_distance(
                    complaints[a]["latitude"],
                    complaints[a]["longitude"],
                    complaints[b]["latitude"],
                    complaints[b]["longitude"],
                )
                <= MAX_DISTANCE_KM
                and abs(
                    (
                        parse_timestamp(complaints[a]["created_at"])
                        - parse_timestamp(complaints[b]["created_at"])
                    ).total_seconds()
                )
                / 3600
                <= MAX_TIME_DIFFERENCE_HOURS
                for a, b in combinations(merged, 2)
            )

            if all_pairs_valid:
                groups.remove(group_i)
                groups.remove(group_j)
                groups.append(merged)

    results = []

    for number, group in enumerate(groups, start=1):
        if len(group) < 2:
            continue

        members = [complaints[i] for i in sorted(group)]

        valid_priorities = [
            item.get("priority")
            for item in members
            if item.get("priority") in PRIORITY_ORDER
        ]

        highest_priority = (
            max(valid_priorities, key=lambda p: PRIORITY_ORDER[p])
            if valid_priorities
            else None
        )

        departments = {
            item.get("predicted_department")
            for item in members
            if item.get("predicted_department")
        }

        coordinates = [(item["latitude"], item["longitude"]) for item in members]

        results.append(
            {
                "cluster_id": f"cluster_{number}",
                "label": members[0].get("title", "Related civic complaints"),
                "department_name": (
                    next(iter(departments)) if len(departments) == 1 else None
                ),
                "complaint_count": len(members),
                "highest_priority": highest_priority,
                "latitude": sum(x[0] for x in coordinates) / len(coordinates),
                "longitude": sum(x[1] for x in coordinates) / len(coordinates),
                "complaint_ids": [item.get("complaint_id") for item in members],
            }
        )

    return results
