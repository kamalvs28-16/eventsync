
import os
from dotenv import load_dotenv

load_dotenv()


def _db_url():
    url = os.environ.get(
        "DATABASE_URL",
        "sqlite:///eventsync.db"
    ).strip().strip("'\"")

    if url.startswith("postgres://"):
        url = url.replace(
            "postgres://",
            "postgresql://",
            1
        )

    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = _db_url()

    CODE_TTL_SECONDS = int(
        os.environ.get("CODE_TTL_SECONDS", 180)
    )

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.environ.get("COOKIE_SECURE") == "1"
    )

    if SQLALCHEMY_DATABASE_URI.startswith("sqlite"):
        SQLALCHEMY_ENGINE_OPTIONS = {
            "connect_args": {"timeout": 15}
        }
    else:
        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True
        }
