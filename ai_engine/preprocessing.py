
import re
import html
import unicodedata


def clean_text(title, description):
    """
    Clean and combine complaint title and description.
    The same function is used during training and prediction.
    """

    title = "" if title is None else str(title)
    description = "" if description is None else str(description)

    text = f"{title} {description}"

    # Decode HTML entities
    text = html.unescape(text)

    # Remove HTML tags
    text = re.sub(r"<[^>]*>", " ", text)

    # Normalize Unicode
    text = unicodedata.normalize("NFKC", text)

    # Convert to lowercase
    text = text.lower()

    # Replace repeated whitespace
    text = re.sub(r"\s+", " ", text)

    return text.strip()
