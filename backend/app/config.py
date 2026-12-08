"""Application configuration. All secrets come from environment variables / backend/.env."""

import os
from dataclasses import dataclass, field
from typing import Optional, Set

from dotenv import load_dotenv
from sqlalchemy.engine import URL, make_url

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)

# Load backend/.env if present (never committed; see .env.example).
# `interpolate=False` ensures `$` characters in passwords are kept literally.
_ENV_PATH = os.path.join(BACKEND_DIR, ".env")
load_dotenv(_ENV_PATH, interpolate=False, override=True)
if os.path.isfile(_ENV_PATH):
    with open(_ENV_PATH, "r", encoding="utf-8-sig") as _fh:
        for _line in _fh:
            _stripped = _line.rstrip("\r\n")
            if _stripped.startswith("DB_PASSWORD="):
                os.environ["DB_PASSWORD"] = _stripped.split("=", 1)[1]


def build_database_url() -> Optional[URL]:
    """Build the MySQL URL from DB_* variables. Returns None when not configured."""
    explicit = os.environ.get("DATABASE_URL", "").strip()
    if explicit:
        return make_url(explicit)

    user = os.environ.get("DB_USER", "").strip()
    if not user:
        return None
    return URL.create(
        drivername="mysql+pymysql",
        username=user,
        password=os.environ.get("DB_PASSWORD", ""),
        host=os.environ.get("DB_HOST", "127.0.0.1").strip(),
        port=int(os.environ.get("DB_PORT", "3306")),
        database=os.environ.get("DB_NAME", "srams_db").strip(),
        query={"charset": "utf8mb4"},
    )


@dataclass
class Config:
    database_url: object = None
    allowed_origins: Set[str] = field(
        default_factory=lambda: {
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:5000",
            "http://localhost:5000",
        }
    )
    max_content_length: int = 16 * 1024  # registration payloads are tiny
    vite_dev_origin: str = "http://127.0.0.1:5173"
    # Hashing is the only place the plaintext password is ever handled.
    password_hash_method: str = "scrypt"

    @classmethod
    def from_env(cls) -> "Config":
        extra = {
            o.strip()
            for o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",")
            if o.strip()
        }
        cfg = cls(database_url=build_database_url())
        cfg.allowed_origins |= extra
        cfg.vite_dev_origin = os.environ.get("VITE_DEV_ORIGIN", cfg.vite_dev_origin)
        return cfg
