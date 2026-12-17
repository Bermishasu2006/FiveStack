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

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    MAX_CONTENT_LENGTH = 1024 * 1024
