"""Conservative extractive summaries that retain key incident details."""

import re


_DURATION = re.compile(
    r"\b(?:since|for\s+\d+|\d+\s+(?:minutes?|hours?|days?|weeks?|months?)|"
    r"yesterday|today|last\s+(?:night|week|month)|ongoing|continuously)\b",
    re.I,
)
_INJURY = re.compile(r"\b(?:injur\w*|hurt|wound\w*|fatal\w*|killed|hospitali[sz]\w*)\b", re.I)
_NEGATION = re.compile(r"\b(?:no|not|never|without|none|neither|cannot|can't|isn't|wasn't)\b", re.I)
_LOCATION = re.compile(
    r"\b(?:near|beside|at|along|between|outside|street|road|park|school|clinic|bus stop|"
    r"residential|intersection|entrance|building)\b",
    re.I,
)
_IMPACT = re.compile(
    r"\b(?:flood\w*|slippery|blocked|danger\w*|contaminat\w*|overflow\w*|"
    r"without\s+(?:water|power|service)|stopped|unable|spread|damage\w*)\b",
    re.I,
)
_HAZARD = re.compile(
    r"\b(?:leak\w*|burst|pipe\w*|pipeline\w*|wire\w*|spark\w*|fire|collapse\w*|"
    r"pothole\w*|sewage|garbage|outage\w*|emergency|theft\w*|injur\w*)\b",
    re.I,
)
_STOP_WORDS = {
    "the", "and", "for", "near", "with", "from", "this", "that", "have", "has",
    "was", "were", "are", "been", "being", "please", "reported", "residents",
}


def _sentence_score(sentence, title_words):
    score = 0
    score += 4 if _DURATION.search(sentence) else 0
    score += 4 if _INJURY.search(sentence) else 0
    score += 3 if _HAZARD.search(sentence) else 0
    score += 3 if _IMPACT.search(sentence) else 0
    score += 2 if _LOCATION.search(sentence) else 0
    score += 2 if _NEGATION.search(sentence) else 0
    words = set(re.findall(r"\b[a-z]{3,}\b", sentence.lower()))
    score += min(2, len(words & title_words))
    return score


def summarize_complaint(title, description, max_words=55):
    """Select and reorder no facts: output sentences are copied from the input."""
    title = "" if title is None else str(title).strip()
    description = "" if description is None else str(description).strip()
    if not description:
        return title
    if isinstance(max_words, bool) or not isinstance(max_words, int) or max_words < 1:
        max_words = 55

    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", description) if part.strip()]
    if not sentences or len(description.split()) <= max_words:
        return description

    title_words = {
        word for word in re.findall(r"\b[a-z]{3,}\b", title.lower())
        if word not in _STOP_WORDS
    }
    ranked = sorted(
        enumerate(sentences),
        key=lambda pair: (-_sentence_score(pair[1], title_words), pair[0]),
    )

    selected = []
    words_used = 0
    for index, sentence in ranked:
        sentence_words = len(sentence.split())
        if words_used + sentence_words <= max_words:
            selected.append((index, sentence))
            words_used += sentence_words

    if not selected:
        return description
    selected.sort(key=lambda pair: pair[0])
    return " ".join(sentence for _, sentence in selected)
