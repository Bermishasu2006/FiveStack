"""Preserve source text and prepare a validated English AI representation."""
import html
import re
import unicodedata

from ai_engine.multilingual.language import detect_language, normalize_unicode
from ai_engine.multilingual.translation import (
    DisabledTranslationProvider, TranslationError,
)


def _validate_translation(value):
    if not isinstance(value, str):
        raise TranslationError("invalid_output")
    text = normalize_unicode(html.unescape(re.sub(r"<[^>]*>", " ", value)))
    if not text or len(text) > 20_000 or not any(ch.isalpha() for ch in text):
        raise TranslationError("invalid_output")
    return text


def process_complaint(title, description, language_hint=None, provider=None):
    original_title = normalize_unicode(title)
    original_description = normalize_unicode(description)
    detected = detect_language(original_title, original_description, language_hint)
    base = {
        "detected_language": detected.language,
        "detected_script": detected.script,
        "language_detection_status": detected.status,
        "processed_title": None,
        "processed_description": None,
        "translation_status": "not_assessed",
        "translation_provider": None,
        "translation_failure_category": None,
        "ready_for_ai": False,
    }
    if detected.language == "en" and detected.confidence is not None:
        return {**base, "processed_title": original_title, "processed_description": original_description,
                "translation_status": "not_required", "ready_for_ai": True}
    if detected.language not in {"ta", "hi"}:
        return {**base, "translation_status": "ambiguous_language",
                "translation_failure_category": detected.status}
    provider = provider or DisabledTranslationProvider()
    if not getattr(provider, "ready", True):
        return {**base, "translation_status": "unavailable",
                "translation_failure_category": "provider_unavailable"}
    try:
        translated_title = _validate_translation(provider.translate(original_title, detected.language, "en"))
        translated_description = _validate_translation(provider.translate(original_description, detected.language, "en"))
    except TranslationError as error:
        return {**base, "translation_status": "unavailable" if error.category == "provider_unavailable" else error.category,
                "translation_provider": getattr(provider, "provider_id", None),
                "translation_failure_category": error.category}
    except Exception:
        return {**base, "translation_status": "provider_error",
                "translation_provider": getattr(provider, "provider_id", None),
                "translation_failure_category": "provider_error"}
    return {**base, "processed_title": translated_title, "processed_description": translated_description,
            "translation_status": "translated",
            "translation_provider": getattr(provider, "provider_id", "configured"),
            "translation_failure_category": None, "ready_for_ai": True}
