import logging
import os

from dotenv import load_dotenv

load_dotenv()

log = logging.getLogger("maison")


def _flag(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    DB_CONNECTION_STRING = os.getenv("DB_CONNECTION_STRING", "")
    DB_TIMEOUT_SECONDS = int(os.getenv("DB_TIMEOUT_SECONDS", "5"))
    JWT_SECRET = os.getenv("JWT_SECRET", "")
    JWT_ISSUER = os.getenv("JWT_ISSUER", "maison-api")
    REMEMBER_DAYS = int(os.getenv("REMEMBER_DAYS", "30"))
    SESSION_DAYS = int(os.getenv("SESSION_DAYS", "1"))
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:4200").split(",") if o.strip()]
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", "5080"))
    DEBUG = _flag("DEBUG")
    CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY", "").strip()
    CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "").strip()
    CLOUDINARY_FOLDER = os.getenv("CLOUDINARY_FOLDER", "maison").strip()
    MAX_QTY = 10
    MIN_PASSWORD = 8


config = Config()
