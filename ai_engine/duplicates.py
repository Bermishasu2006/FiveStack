"""Conservative, location-aware suggestions for potentially related incidents."""

import math
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import FeatureUnion

from ai_engine.preprocessing import clean_text


SIMILARITY_THRESHOLD = 0.55
MAX_DISTANCE_KM = 1.0
MAX_TIME_DIFFERENCE_DAYS = 30
MAX_DUPLICATES = 5


def _normalise_location(value):
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value.lower())).strip()


def _coordinates(record):
    latitude, longitude = record.get("latitude"), record.get("longitude")
    if latitude is None and longitude is None:
        return None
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


def _parse_time(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _distance_km(first, second):
    from math import atan2, cos, radians, sin, sqrt

    lat1, lon1, lat2, lon2 = map(radians, (*first, *second))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 6371.0 * 2 * atan2(sqrt(a), sqrt(1 - a))


def _location_score(incoming, historical):
    first, second = _coordinates(incoming), _coordinates(historical)
    if first is not None and second is not None:
        distance = _distance_km(first, second)
        if distance > MAX_DISTANCE_KM:
            return None
        return 1.0 - distance / MAX_DISTANCE_KM

    # If either coordinate pair is unavailable, use names only when both are
    # present and strongly similar. Missing location is never treated as equal.
    first_name = _normalise_location(incoming.get("location_name"))
    second_name = _normalise_location(historical.get("location_name"))
    if not first_name or not second_name:
        return None
    name_score = SequenceMatcher(None, first_name, second_name).ratio()
    if first_name != second_name and name_score < 0.85:
        return None
    return name_score


def _time_score(incoming, historical):
    first, second = _parse_time(incoming.get("created_at")), _parse_time(historical.get("created_at"))
    if first is None or second is None:
        return None
    days = abs((first - second).total_seconds()) / 86400
    if days > MAX_TIME_DIFFERENCE_DAYS:
        return None
    return 1.0 - days / MAX_TIME_DIFFERENCE_DAYS


def _combined_similarity(text_score, location_score, time_score):
    # Text remains the majority of the score. Location and time can support a
    # suggestion but cannot make unrelated text pass the existing threshold.
    weights = [(text_score, 0.75), (location_score, 0.20), (time_score, 0.05)]
    available = [(score, weight) for score, weight in weights if score is not None]
    return sum(score * weight for score, weight in available) / sum(weight for _, weight in available)


def find_duplicates(complaint, historical_complaints, threshold=SIMILARITY_THRESHOLD):
    """Return up to five location/time-compatible candidates, never merge records."""
    if not isinstance(complaint, dict) or not isinstance(historical_complaints, (list, tuple)):
        return []
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        return []

    incoming_text = clean_text(
        complaint.get("processed_title") or complaint.get("title", ""),
        complaint.get("processed_description") or complaint.get("description", ""),
    )
    if not incoming_text:
        return []

    valid = []
    seen_ids = set()
    current_id = complaint.get("complaint_id")
    for index, item in enumerate(historical_complaints):
        if not isinstance(item, dict):
            continue
        complaint_id = item.get("complaint_id")
        if not isinstance(complaint_id, str) or not complaint_id.strip():
            continue
        if complaint_id == current_id or complaint_id in seen_ids:
            continue
        # Multilingual records without validated English processing are excluded.
        if item.get("detected_language") not in {None, "en"} and not (
            item.get("processed_title") and item.get("processed_description")
        ):
            continue
        text = clean_text(
            item.get("processed_title") or item.get("title", ""),
            item.get("processed_description") or item.get("description", ""),
        )
        if not text:
            continue
        valid.append((index, item, text))
        seen_ids.add(complaint_id)
    if not valid:
        return []

    vectorizer = FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
        ("character", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
    ], transformer_weights={"word": 0.7, "character": 0.3})
    try:
        matrix = vectorizer.fit_transform([incoming_text] + [entry[2] for entry in valid])
    except ValueError:
        return []
    text_scores = cosine_similarity(matrix[0:1], matrix[1:])[0]

    matches = []
    for (_, item, _), raw_text_score in zip(valid, text_scores):
        location_score = _location_score(complaint, item)
        if location_score is None:
            continue
        time_score = _time_score(complaint, item)
        # A valid but distant timestamp rules out the candidate; missing or
        # malformed timestamps simply contribute no temporal evidence.
        if _parse_time(complaint.get("created_at")) and _parse_time(item.get("created_at")) and time_score is None:
            continue
        score = _combined_similarity(float(raw_text_score), location_score, time_score)
        if score >= threshold:
            matches.append({
                "complaint_id": item["complaint_id"],
                "title": item.get("title", "") if isinstance(item.get("title", ""), str) else "",
                "similarity": round(score, 4),
            })

    matches.sort(key=lambda item: (-item["similarity"], item["complaint_id"]))
    return matches[:MAX_DUPLICATES]
