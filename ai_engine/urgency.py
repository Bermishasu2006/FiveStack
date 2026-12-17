"""Transparent, advisory keyword rules for complaint priority."""

import re


PRIORITY_LEVELS = ("Low", "Medium", "High", "Critical")
PRIORITY_RANK = {name: rank for rank, name in enumerate(PRIORITY_LEVELS)}

CRITICAL_INDICATORS = (
    "exposed live wire",
    "live electrical wire",
    "electric shock",
    "electrocution",
    "electrical fire",
    "fire caused by electrical",
    "active fire",
    "building collapse",
    "building is collapsing",
    "person trapped",
    "immediate danger",
    "life threatening",
)

HIGH_INDICATORS = (
    "exposed electrical wire",
    "exposed wiring",
    "electrical sparks",
    "sparks from electrical",
    "sparks from a power",
    "burst water pipe",
    "water pipe burst",
    "burst pipeline",
    "pipeline burst",
    "burst water pipeline",
    "water pipeline burst",
    "severe water leakage",
    "water leakage is severe",
    "continuous water leakage",
    "continuous leaking water",
    "continuously leaking",
    "leaking continuously",
    "water is leaking continuously",
    "pipeline is leaking continuously",
    "major water leakage",
    "major water leak",
    "water main break",
    "water main has broken",
    "flooding from a water pipe",
    "sewage overflow",
    "contaminated drinking water",
    "unsafe drinking water",
    "water contamination",
    "contaminated public water",
    "road collapse",
    "collapsed road",
    "dangerous road",
    "severe road damage",
    "large pothole",
    "tree fallen on road",
    "medical emergency",
    "patient in critical condition",
    "serious public health risk",
)

MEDIUM_INDICATORS = (
    "water shortage",
    "irregular water supply",
    "water pipe leakage",
    "water pipe leak",
    "pipe is leaking",
    "water pipe is leaking",
    "water leakage",
    "water leak",
    "water wastage",
    "street light not working",
    "streetlight not working",
    "damaged road",
    "pothole",
    "drain blockage",
    "electricity interruption",
    "power outage",
    "power interruption",
    "garbage accumulation",
    "missed garbage collection",
)


def _normalise(value):
    if value is None:
        return ""
    text = str(value).lower().replace("’", "'")
    text = re.sub(r"[^a-z0-9']+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _phrase_matches(text, phrase):
    pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
    return list(re.finditer(pattern, text))


def _is_negated(text, start):
    """Check only the local clause, so one denial cannot cancel another hazard."""
    prefix = text[:start]
    clause_start = max((prefix.rfind(mark) for mark in ".!?;"), default=-1) + 1
    clause = prefix[clause_start:].strip()
    # Contrast terms begin a new factual assertion ("no leak, but sparks are present").
    contrast = re.search(r"\b(?:but|however|although|yet)\b", clause)
    if contrast:
        clause = clause[contrast.end():].strip()
    # A separate assertion after "and" is evaluated independently. This
    # prevents "no leak and electrical sparks are present" suppressing sparks.
    conjunction = re.search(r"\b(?:and|but|however|yet)\b", clause)
    if conjunction:
        clause = clause[conjunction.end():].strip()
    words = clause.split()
    local = " ".join(words[-7:])
    return bool(re.search(
        r"(?:\bno\b|\bnot\b|\bnever\b|\bwithout\b|\babsence of\b|\bfree of\b)"
        r"(?:\s+\w+){0,4}\s*$",
        local,
    ))


def _active_indicator(text, phrase):
    return any(not _is_negated(text, match.start()) for match in _phrase_matches(text, phrase))


def detect_urgency(title, description):
    """Return an advisory priority and a readable reason for active indicators."""
    text = _normalise(f"{'' if title is None else title} {'' if description is None else description}")

    for priority, phrases, explanation in (
        ("Critical", CRITICAL_INDICATORS, "Potential immediate safety hazard detected"),
        ("High", HIGH_INDICATORS, "Potential serious infrastructure or public-health hazard detected"),
        ("Medium", MEDIUM_INDICATORS, "Civic maintenance or service issue detected"),
    ):
        for phrase in phrases:
            if _active_indicator(text, phrase):
                return {
                    "priority": priority,
                    "urgency_reason": f"{explanation}: {phrase}.",
                }

    return {
        "priority": "Low",
        "urgency_reason": (
            "No configured urgency indicators detected. This does not confirm that the complaint is safe."
        ),
    }
