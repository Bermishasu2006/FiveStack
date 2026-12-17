
import re

PRIORITY_LEVELS = ["Low", "Medium", "High", "Critical"]

CRITICAL_KEYWORDS = [
    "exposed live wire",
    "electric shock",
    "electrocution",
    "building collapse",
    "building is collapsing",
    "active fire",
    "person trapped",
    "immediate danger",
    "life threatening"
]

HIGH_KEYWORDS = [
    "sewage overflow",
    "contaminated drinking water",
    "unsafe drinking water",
    "major water leakage",
    "road collapse",
    "large pothole",
    "medical emergency",
    "dangerous road",
    "tree fallen on road"
]

MEDIUM_KEYWORDS = [
    "water shortage",
    "irregular water supply",
    "garbage accumulation",
    "street light not working",
    "damaged road",
    "pothole",
    "drain blockage",
    "electricity interruption"
    "water pipe leakage",
    "pipe is leaking",
    "water pipe is leaking",
    "continuous water leakage",
    "water wastage"
]

def detect_urgency(title, description):
    """
    Detect complaint priority using transparent keyword rules.
    Returns priority and explanation.
    """

    text = f"{title} {description}".lower()
    text = re.sub(r"\s+", " ", text).strip()

    # Critical safety conditions
    for keyword in CRITICAL_KEYWORDS:
        if keyword in text:
            # Avoid triggering on simple negation.
            pattern = rf"\b(?:no|not|never|without)\s+(?:\w+\s+){{0,2}}{re.escape(keyword)}\b"
            if not re.search(pattern, text):
                return {
                    "priority": "Critical",
                    "urgency_reason": (
                        f"Potential immediate safety risk detected: {keyword}."
                    )
                }

    # High priority conditions
    for keyword in HIGH_KEYWORDS:
        if keyword in text:
            return {
                "priority": "High",
                "urgency_reason": (
                    f"Potential serious public safety or infrastructure issue: {keyword}."
                )
            }

    # Medium priority conditions
    for keyword in MEDIUM_KEYWORDS:
        if keyword in text:
            return {
                "priority": "Medium",
                "urgency_reason": (
                    f"Routine civic infrastructure issue detected: {keyword}."
                )
            }

    return {
        "priority": "Low",
        "urgency_reason": (
            "No configured urgency indicators detected. "
            "This does not confirm that the complaint is safe."
        )
    }
