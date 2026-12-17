"""Application-scoped multilingual preprocessing and translation provider."""
from flask import current_app

from ai_engine.multilingual.preprocessing import process_complaint
from ai_engine.multilingual.translation import create_translation_provider


def get_translation_provider():
    provider = current_app.extensions.get("civicpulse_translation_provider")
    if provider is None:
        keys = (
            "CIVICPULSE_TRANSLATION_ENABLED", "CIVICPULSE_TRANSLATION_PROVIDER",
            "CIVICPULSE_TRANSLATION_HTTP_URL", "CIVICPULSE_TRANSLATION_HTTP_TOKEN",
            "CIVICPULSE_TRANSLATION_ALLOW_LOCAL_HTTP", "CIVICPULSE_TRANSLATION_TIMEOUT_SECONDS",
            "CIVICPULSE_INDIC_EN_MODEL_PATH", "CIVICPULSE_EN_INDIC_MODEL_PATH",
        )
        provider = create_translation_provider({key: current_app.config.get(key) for key in keys})
        current_app.extensions["civicpulse_translation_provider"] = provider
    return provider


def preprocess_complaint(title, description, language_hint=None):
    return process_complaint(title, description, language_hint, get_translation_provider())
