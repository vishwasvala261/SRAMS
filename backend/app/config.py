"""Application configuration. All secrets come from environment variables / backend/.env."""

import os
import secrets
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Dict, Optional, Set

from dotenv import load_dotenv
from sqlalchemy.engine import URL, make_url

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)

# Load backend/.env if present (never committed; see .env.example).
# `interpolate=False` ensures `$` characters in passwords/keys are kept literally.
_ENV_PATH = os.path.join(BACKEND_DIR, ".env")
load_dotenv(_ENV_PATH, interpolate=False, override=True)
if os.path.isfile(_ENV_PATH):
    with open(_ENV_PATH, "r", encoding="utf-8-sig") as _fh:
        for _line in _fh:
            _stripped = _line.rstrip("\r\n")
            if _stripped.startswith("DB_PASSWORD="):
                os.environ["DB_PASSWORD"] = _stripped.split("=", 1)[1]
            elif _stripped.startswith("SECRET_KEY="):
                os.environ["SECRET_KEY"] = _stripped.split("=", 1)[1]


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


def build_database_connect_args() -> Dict[str, object]:
    """Build optional MySQL connect_args (passes SSL CA when DB_SSL_CA is set)."""
    ssl_ca = os.environ.get("DB_SSL_CA", "").strip()
    if ssl_ca:
        return {"ssl": {"ca": ssl_ca}}
    return {}


def _resolve_secret_key() -> str:
    configured = os.environ.get("SECRET_KEY", "").strip()
    if configured:
        return configured
    if os.environ.get("FLASK_ENV", "").strip().lower() == "production":
        raise RuntimeError("SECRET_KEY environment variable is required in production.")
    # Ephemeral cryptographic fallback for isolated local test processes only
    return secrets.token_hex(32)


@dataclass
class Config:
    database_url: object = None
    database_connect_args: Dict[str, object] = field(default_factory=dict)
    secret_key: str = field(default_factory=_resolve_secret_key)
    auth_secret_key: str = field(default_factory=_resolve_secret_key)
    auth_token_max_age_seconds: int = 86400
    session_cookie_name: str = "srams_admin_session"
    session_cookie_httponly: bool = True
    session_cookie_samesite: str = "Lax"
    session_cookie_secure: bool = False
    session_ttl_seconds: int = 28800  # 8 hours
    allowed_origins: Set[str] = field(
        default_factory=lambda: {
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:5000",
            "http://localhost:5000",
        }
    )
    max_content_length: int = 32 * 1024 * 1024  # supports multipart inspection photo uploads
    max_photo_size_bytes: int = 5 * 1024 * 1024  # 5 MB per photograph
    max_photos_per_inspection: int = 20
    inspection_upload_dir: str = field(
        default_factory=lambda: os.path.join(BACKEND_DIR, "storage", "inspections")
    )
    vite_dev_origin: str = "http://127.0.0.1:5173"
    road_lookup_api_url: str = ""
    password_hash_method: str = "scrypt"

    @property
    def permanent_session_lifetime(self) -> timedelta:
        return timedelta(seconds=self.session_ttl_seconds)

    @classmethod
    def from_env(cls) -> "Config":
        extra = {
            o.strip()
            for o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",")
            if o.strip()
        }
        is_prod = os.environ.get("FLASK_ENV", "").strip().lower() == "production"
        cookie_secure_env = os.environ.get("SESSION_COOKIE_SECURE", "").strip().lower()
        cookie_secure = is_prod or cookie_secure_env in {"1", "true", "yes"}
        ttl = int(os.environ.get("SESSION_TTL_SECONDS", "28800"))

        cfg = cls(
            database_url=build_database_url(),
            database_connect_args=build_database_connect_args(),
            secret_key=_resolve_secret_key(),
            session_cookie_secure=cookie_secure,
            session_ttl_seconds=max(60, ttl),
            inspection_upload_dir=os.environ.get(
                "INSPECTION_UPLOAD_DIR",
                os.path.join(BACKEND_DIR, "storage", "inspections"),
            ).strip()
            or os.path.join(BACKEND_DIR, "storage", "inspections"),
        )
        cfg.allowed_origins |= extra
        cfg.vite_dev_origin = os.environ.get("VITE_DEV_ORIGIN", cfg.vite_dev_origin)
        cfg.road_lookup_api_url = os.environ.get("ROAD_LOOKUP_API_URL", "").strip()
        return cfg
