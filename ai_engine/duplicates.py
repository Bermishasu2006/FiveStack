from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ai_engine.preprocessing import clean_text

SIMILARITY_THRESHOLD = 0.55


def find_duplicates(complaint, historical_complaints, threshold=SIMILARITY_THRESHOLD):
    """
    Find potentially similar historical complaints.

    complaint:
        Dictionary containing title and description.

    historical_complaints:
        List of historical complaint dictionaries.
    """

    if not historical_complaints:
        return []

    incoming_text = clean_text(
        complaint.get("title", ""), complaint.get("description", "")
    )

    if not incoming_text.strip():
        return []

    historical_texts = []

    for item in historical_complaints:
        text = clean_text(item.get("title", ""), item.get("description", ""))
        historical_texts.append(text)

    valid_indices = [
        index for index, text in enumerate(historical_texts) if text.strip()
    ]

    if not valid_indices:
        return []

    valid_texts = [historical_texts[i] for i in valid_indices]

    vectorizer = TfidfVectorizer(ngram_range=(1, 2))

    try:
        vectors = vectorizer.fit_transform([incoming_text] + valid_texts)
    except ValueError:
        return []

    similarities = cosine_similarity(vectors[0:1], vectors[1:])[0]
    print("Similarity scores:", similarities)

    matches = []

    for position, score in enumerate(similarities):
        if score >= threshold:
            original_index = valid_indices[position]
            item = historical_complaints[original_index]

            if complaint.get("complaint_id") is not None and item.get(
                "complaint_id"
            ) == complaint.get("complaint_id"):
                continue

            matches.append(
                {
                    "complaint_id": item.get("complaint_id"),
                    "title": item.get("title", ""),
                    "similarity": round(float(score), 4),
                }
            )

    matches.sort(key=lambda item: item["similarity"], reverse=True)

    return matches[:5]
