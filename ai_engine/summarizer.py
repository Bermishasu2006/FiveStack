
import re

from ai_engine.preprocessing import clean_text


def summarize_complaint(title, description, max_words=45):
    """
    Generate a short extractive complaint summary.
    Uses original sentences and does not generate new facts.
    """

    original_text = f"{title}. {description}".strip()

    if not description or not description.strip():
        return title.strip() if title else ""

    # Split description into individual sentences.
    sentences = re.split(
        r'(?<=[.!?])\s+',
        description.strip()
    )

    sentences = [s.strip() for s in sentences if s.strip()]

    if not sentences:
        return original_text

    # Short complaints do not need summarisation.
    if len(description.split()) <= max_words:
        return description.strip()

    # Identify important words from the complete complaint.
    cleaned_text = clean_text(title, description)
    words = re.findall(r'\b[a-z]{3,}\b', cleaned_text)

    stop_words = {
        "the", "and", "for", "near", "with",
        "from", "this", "that", "have", "has",
        "was", "were", "are", "been", "being"
    }

    keywords = {
        word for word in words
        if word not in stop_words
    }

    scored_sentences = []

    for index, sentence in enumerate(sentences):
        sentence_words = set(
            re.findall(r'\b[a-z]{3,}\b', sentence.lower())
        )

        overlap = len(sentence_words & keywords)

        # Prefer informative sentences and preserve original order.
        score = overlap / max(len(sentence_words), 1)

        scored_sentences.append((score, index, sentence))

    # Select informative sentences.
    ranked = sorted(
        scored_sentences,
        key=lambda item: item[0],
        reverse=True
    )

    selected = []
    word_count = 0

    for score, index, sentence in ranked:
        sentence_length = len(sentence.split())

        if word_count + sentence_length <= max_words:
            selected.append((index, sentence))
            word_count += sentence_length

    # If no complete sentence fits, return the original description.
    if not selected:
        return description.strip()

    # Restore original sentence order.
    selected.sort(key=lambda item: item[0])

    return " ".join(sentence for _, sentence in selected)
