import os
from pathlib import Path
from datetime import timedelta

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")

    DATABASE = os.getenv(
        "DATABASE", str(BASE_DIR / "instance" / "civicpulse.db")
    )

    HOST = os.getenv("BACKEND_HOST", "127.0.0.1")
    PORT = int(os.getenv("BACKEND_PORT", "5000"))

    DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"

    FRONTEND_ORIGIN = os.getenv(
        "FRONTEND_ORIGIN",
        "http://localhost:5173"
    )
    TRUSTED_ORIGINS = tuple(
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "TRUSTED_ORIGINS", FRONTEND_ORIGIN
        ).split(",")
        if origin.strip()
    )

    AI_ENABLED = (
        os.getenv("AI_ENABLED", "false").lower()
        == "true"
    )
    CIVICPULSE_TRANSLATION_ENABLED = os.getenv("CIVICPULSE_TRANSLATION_ENABLED", "false")
    CIVICPULSE_TRANSLATION_PROVIDER = os.getenv("CIVICPULSE_TRANSLATION_PROVIDER", "disabled")
    CIVICPULSE_TRANSLATION_HTTP_URL = os.getenv("CIVICPULSE_TRANSLATION_HTTP_URL", "")
    CIVICPULSE_TRANSLATION_HTTP_TOKEN = os.getenv("CIVICPULSE_TRANSLATION_HTTP_TOKEN", "")
    CIVICPULSE_TRANSLATION_ALLOW_LOCAL_HTTP = os.getenv("CIVICPULSE_TRANSLATION_ALLOW_LOCAL_HTTP", "false")
    CIVICPULSE_TRANSLATION_TIMEOUT_SECONDS = os.getenv("CIVICPULSE_TRANSLATION_TIMEOUT_SECONDS", "8")
    CIVICPULSE_INDIC_EN_MODEL_PATH = os.getenv("CIVICPULSE_INDIC_EN_MODEL_PATH", "")
    CIVICPULSE_EN_INDIC_MODEL_PATH = os.getenv("CIVICPULSE_EN_INDIC_MODEL_PATH", "")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    MAX_CONTENT_LENGTH = 1024 * 1024
