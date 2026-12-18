import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///eventsync.db")
    CODE_TTL_SECONDS = int(os.environ.get("CODE_TTL_SECONDS", 180))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    if SQLALCHEMY_DATABASE_URI.startswith("sqlite"):
        # Wait for the write lock instead of failing immediately
        SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"timeout": 15}}