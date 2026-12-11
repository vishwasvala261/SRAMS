"""Application configuration. All secrets come from process env, backend/.env, or external .env."""

import os
import secrets
import ssl
import sys
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Dict, Optional, Set

# On Windows (e.g. under Smart App Control), disable SQLAlchemy's unsigned Cython
# extension probe before importing sqlalchemy so it runs cleanly in pure Python.
if sys.platform == "win32":
    os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT_RUNTIME", "1")

from dotenv import load_dotenv
from sqlalchemy.engine import URL, make_url

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)
_LOCAL_ENV_PATH = Path(PROJECT_ROOT) / ".env"
_BACKEND_ENV_PATH = Path(BACKEND_DIR) / ".env"

# Load portable project-local files first. An external file is only loaded when
# its path is explicitly supplied through SRAMS_ENV_FILE; no workstation path is
# assumed. Existing process environment values always take precedence.
for _env_path in (_BACKEND_ENV_PATH, _LOCAL_ENV_PATH):
    if _env_path.is_file():
        load_dotenv(dotenv_path=_env_path, interpolate=False, override=False)

_EXTERNAL_ENV_RAW = os.environ.get("SRAMS_ENV_FILE", "").strip()
EXTERNAL_ENV_PATH = Path(_EXTERNAL_ENV_RAW).expanduser() if _EXTERNAL_ENV_RAW else None
if EXTERNAL_ENV_PATH is not None:
    if not EXTERNAL_ENV_PATH.is_file():
        raise RuntimeError("SRAMS_ENV_FILE must point to an existing environment file.")
    load_dotenv(dotenv_path=EXTERNAL_ENV_PATH, interpolate=False, override=False)


def _is_truthy(raw: str, default: bool = True) -> bool:
    val = str(raw or "").strip().lower()
    if not val:
        return default
    return val not in {"0", "false", "no", "off", "disabled"}


def resolve_project_path(raw: str, default_path: str | Path) -> str:
    """Resolve configured relative paths from the repository root."""
    raw_value = str(raw or "").strip()
    candidate = Path(raw_value).expanduser() if raw_value else Path(default_path)
    if not candidate.is_absolute():
        candidate = Path(PROJECT_ROOT) / candidate
    return str(candidate.resolve(strict=False))


def default_gis_data_dir() -> str:
    return resolve_project_path(
        os.environ.get("GIS_DATA_DIR", ""),
        Path(BACKEND_DIR) / "storage" / "gis",
    )


def default_gis_backup_dir() -> str:
    return str(Path(default_gis_data_dir()) / "backups")


def default_gis_partitions_dir() -> str:
    return str(Path(default_gis_data_dir()) / "partitions")


def _build_mysql_url_from_vars(
    user_var: str,
    password_var: str,
    host_var: str,
    port_var: str,
    name_var: str,
    *,
    fallback_host: str = "127.0.0.1",
    fallback_port: str = "3306",
    fallback_name: str = "srams_db",
) -> Optional[URL]:
    user = os.environ.get(user_var, "").strip()
    if not user:
        return None
    host = os.environ.get(host_var, "").strip() or fallback_host
    port_text = os.environ.get(port_var, "").strip() or fallback_port
    database = os.environ.get(name_var, "").strip() or fallback_name
    return URL.create(
        drivername="mysql+pymysql",
        username=user,
        password=os.environ.get(password_var, ""),
        host=host,
        port=int(port_text),
        database=database,
        query={"charset": "utf8mb4"},
    )


def build_database_url() -> Optional[URL]:
    """Build the runtime MySQL URL (`DB_*`, e.g. `srams_app`). Returns None when unconfigured."""
    explicit = os.environ.get("DATABASE_URL", "").strip()
    if explicit:
        return make_url(explicit)
    return _build_mysql_url_from_vars(
        "DB_USER",
        "DB_PASSWORD",
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
    )


def build_migration_database_url() -> Optional[URL]:
    """
    Build the optional DDL/migration MySQL URL (`DB_MIGRATION_*`, e.g. `srams_migrator`).
    Returns None when disabled (`DB_MIGRATION_ENABLED=false`) or unconfigured.
    Never overrides or alters `build_database_url()`.
    """
    if not _is_truthy(os.environ.get("DB_MIGRATION_ENABLED", ""), default=True):
        return None

    explicit = os.environ.get("DB_MIGRATION_URL", "").strip()
    if explicit:
        return make_url(explicit)

    return _build_mysql_url_from_vars(
        "DB_MIGRATION_USER",
        "DB_MIGRATION_PASSWORD",
        "DB_MIGRATION_HOST",
        "DB_MIGRATION_PORT",
        "DB_MIGRATION_NAME",
        fallback_host=os.environ.get("DB_HOST", "127.0.0.1").strip() or "127.0.0.1",
        fallback_port=os.environ.get("DB_PORT", "3306").strip() or "3306",
        fallback_name=os.environ.get("DB_NAME", "srams_db").strip() or "srams_db",
    )


def build_database_connect_args(database_url: Optional[URL] = None) -> Dict[str, object]:
    """Require a valid CA and certificate/hostname verification for MySQL connections."""
    if database_url is None:
        database_url = build_database_url()
    if database_url is None:
        return {}
    if database_url.drivername.startswith("sqlite"):
        return {}
    if not database_url.drivername.startswith("mysql"):
        return {}

    ssl_ca = os.environ.get("DB_SSL_CA", "").strip()
    if not ssl_ca:
        raise RuntimeError("DB_SSL_CA is required for MySQL connections.")

    ca_path = Path(resolve_project_path(ssl_ca, ssl_ca))
    if not ca_path.is_file():
        raise RuntimeError("DB_SSL_CA must point to an existing CA certificate bundle.")
    try:
        # Validate the PEM bundle now so a bad path/contents fails before an engine is used.
        ssl.create_default_context(cafile=str(ca_path))
    except (OSError, ssl.SSLError, ValueError):
        raise RuntimeError("DB_SSL_CA must point to a valid CA certificate bundle.") from None

    # Use PyMySQL's direct options. Mixing these with its `ssl` dictionary causes
    # PyMySQL to replace that dictionary, which can silently discard its CA path.
    return {
        "ssl_ca": str(ca_path),
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }


def _resolve_secret_key() -> str:
    configured = (
        os.environ.get("SECRET_KEY", "").strip()
        or os.environ.get("FLASK_SECRET_KEY", "").strip()
        or os.environ.get("SRAMS_AUTH_SECRET", "").strip()
    )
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
    migration_database_url: object = None
    secret_key: str = field(default_factory=_resolve_secret_key)
    session_cookie_name: str = "srams_admin_session"
    session_cookie_httponly: bool = True
    session_cookie_samesite: str = "Lax"
    session_cookie_secure: bool = False
    session_ttl_seconds: int = 28800  # 8 hours
    allowed_origins: Set[str] = field(
        default_factory=lambda: {
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:5174",
            "http://localhost:5174",
            "http://127.0.0.1:5000",
            "http://localhost:5000",
        }
    )
    max_content_length: int = 32 * 1024 * 1024
    max_image_upload_bytes: int = 10 * 1024 * 1024
    max_photo_size_bytes: int = 5 * 1024 * 1024
    max_photos_per_inspection: int = 20
    inspection_upload_dir: str = field(
        default_factory=lambda: os.path.join(BACKEND_DIR, "storage", "inspections")
    )
    registration_max_content_length: int = 16 * 1024
    rate_limit_enabled: bool = True
    allow_public_department_registration: bool = True
    registration_bootstrap_token: str = ""
    vite_dev_origin: str = "http://127.0.0.1:5173"
    road_lookup_api_url: str = ""
    password_hash_method: str = "scrypt"
    auth_secret_key: str = field(default_factory=_resolve_secret_key)
    auth_token_max_age_seconds: int = 8 * 3600

    # National & Regional GIS settings
    gis_data_dir: str = field(
        default_factory=lambda: str(Path(BACKEND_DIR) / "storage" / "gis")
    )
    gis_pbf_path: str = field(
        default_factory=lambda: str(
            Path(BACKEND_DIR) / "storage" / "osm" / "india-latest.osm.pbf"
        )
    )
    gis_pbf_url: str = "https://download.geofabrik.de/asia/india/india-latest.osm.pbf"
    gis_max_segment_length_m: float = 100.0
    gis_mysql_data_directory: str = ""
    gis_tile_cache_seconds: int = 300
    gis_privacy_storage_dir: str = field(
        default_factory=lambda: str(Path(BACKEND_DIR) / "storage" / "privacy")
    )
    gis_gps_max_accuracy_m: float = 50.0
    gis_gps_match_max_distance_m: float = 35.0
    gis_duplicate_radius_m: float = 25.0
    gis_place_search_url: str = "https://nominatim.openstreetmap.org/search"
    gis_place_search_contact: str = ""
    gis_place_search_timeout_seconds: float = 5.0
    gis_osm_geocoder_url: str = "https://nominatim.openstreetmap.org/search"
    gis_osm_overpass_url: str = "https://overpass-api.de/api/interpreter"
    gis_osm_hosted_base_url: str = "https://api.overpass.ch/v1"
    gis_osm_hosted_api_key: str = ""
    gis_osm_public_fallback_enabled: bool = False
    gis_osm_discovery_timeout_seconds: float = 12.0
    gis_osm_discovery_user_agent: str = "SRAMS-Road-Discovery/1.0"

    # AI Road Damage Detection (YOLOv8n custom road damage model)
    ai_damage_enabled: bool = True
    ai_damage_model_path: str = field(
        default_factory=lambda: os.path.join(BACKEND_DIR, "ai_models", "best.pt")
    )
    # Lower global inference threshold for two-stage per-class filtering.
    # Experimental class thresholds were derived from exploratory test-set curves
    # and should be recalibrated using validation data before final reporting.
    ai_damage_confidence_threshold: float = 0.20
    ai_damage_iou_threshold: float = 0.45
    ai_damage_class_thresholds: Dict[int, float] = field(
        default_factory=lambda: {
            0: 0.357,
            1: 0.475,
            2: 0.285,
            3: 0.293,
        }
    )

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
            database_url=(database_url := build_database_url()),
            database_connect_args=build_database_connect_args(database_url),
            migration_database_url=build_migration_database_url(),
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
        cfg.gis_data_dir = resolve_project_path(
            os.environ.get("GIS_DATA_DIR", ""), cfg.gis_data_dir
        )
        cfg.gis_pbf_path = resolve_project_path(
            os.environ.get("GIS_PBF_PATH", ""), cfg.gis_pbf_path
        )
        cfg.gis_pbf_url = os.environ.get("GIS_PBF_URL", cfg.gis_pbf_url)
        cfg.gis_max_segment_length_m = float(
            os.environ.get("GIS_MAX_SEGMENT_LENGTH_M", str(cfg.gis_max_segment_length_m))
        )
        cfg.gis_mysql_data_directory = os.environ.get(
            "GIS_MYSQL_DATA_DIRECTORY", cfg.gis_mysql_data_directory
        ).strip()
        cfg.gis_tile_cache_seconds = int(
            os.environ.get("GIS_TILE_CACHE_SECONDS", str(cfg.gis_tile_cache_seconds))
        )
        cfg.gis_privacy_storage_dir = resolve_project_path(
            os.environ.get("GIS_PRIVACY_STORAGE_DIR", ""),
            cfg.gis_privacy_storage_dir,
        )
        cfg.gis_gps_max_accuracy_m = float(
            os.environ.get("GIS_GPS_MAX_ACCURACY_M", str(cfg.gis_gps_max_accuracy_m))
        )
        cfg.gis_gps_match_max_distance_m = float(
            os.environ.get("GIS_GPS_MATCH_MAX_DISTANCE_M", str(cfg.gis_gps_match_max_distance_m))
        )
        cfg.gis_duplicate_radius_m = float(
            os.environ.get("GIS_DUPLICATE_RADIUS_M", str(cfg.gis_duplicate_radius_m))
        )
        cfg.gis_place_search_url = os.environ.get("GIS_PLACE_SEARCH_URL", cfg.gis_place_search_url).strip()
        cfg.gis_place_search_contact = os.environ.get("GIS_PLACE_SEARCH_CONTACT", "").strip()
        cfg.gis_place_search_timeout_seconds = float(
            os.environ.get("GIS_PLACE_SEARCH_TIMEOUT_SECONDS", str(cfg.gis_place_search_timeout_seconds))
        )
        cfg.gis_osm_geocoder_url = os.environ.get(
            "GIS_OSM_GEOCODER_URL", cfg.gis_osm_geocoder_url
        ).strip()
        cfg.gis_osm_overpass_url = os.environ.get(
            "GIS_OSM_OVERPASS_URL", cfg.gis_osm_overpass_url
        ).strip()
        cfg.gis_osm_hosted_base_url = os.environ.get(
            "GIS_OSM_HOSTED_BASE_URL", cfg.gis_osm_hosted_base_url
        ).strip().rstrip("/")
        cfg.gis_osm_hosted_api_key = os.environ.get(
            "GIS_OSM_HOSTED_API_KEY", ""
        ).strip()
        cfg.gis_osm_public_fallback_enabled = _is_truthy(
            os.environ.get("GIS_OSM_PUBLIC_OVERPASS_FALLBACK_ENABLED", "false"),
            default=False,
        )
        cfg.gis_osm_discovery_timeout_seconds = float(
            os.environ.get(
                "GIS_OSM_DISCOVERY_TIMEOUT_SECONDS",
                str(cfg.gis_osm_discovery_timeout_seconds),
            )
        )
        cfg.gis_osm_discovery_user_agent = os.environ.get(
            "GIS_OSM_DISCOVERY_USER_AGENT", cfg.gis_osm_discovery_user_agent
        ).strip() or cfg.gis_osm_discovery_user_agent
        cfg.ai_damage_enabled = _is_truthy(
            os.environ.get("SRAMS_AI_DAMAGE_ENABLED", "true"), default=True
        )
        cfg.ai_damage_model_path = resolve_project_path(
            os.environ.get("SRAMS_AI_MODEL_PATH", ""),
            cfg.ai_damage_model_path,
        )
        cfg.ai_damage_confidence_threshold = float(
            os.environ.get(
                "SRAMS_AI_CONF_THRESHOLD", str(cfg.ai_damage_confidence_threshold)
            )
        )
        cfg.ai_damage_iou_threshold = float(
            os.environ.get("SRAMS_AI_IOU_THRESHOLD", str(cfg.ai_damage_iou_threshold))
        )
        raw_cls_thresh = os.environ.get("SRAMS_AI_CLASS_THRESHOLDS", "").strip()
        if raw_cls_thresh:
            import json as _json
            parsed = _json.loads(raw_cls_thresh)
            if isinstance(parsed, dict):
                cfg.ai_damage_class_thresholds = {
                    int(k): float(v) for k, v in parsed.items()
                }
        cfg.rate_limit_enabled = _is_truthy(
            os.environ.get("SRAMS_RATE_LIMIT_ENABLED", "true"), default=True
        )
        if _is_truthy(os.environ.get("SRAMS_RESTRICT_ADMIN_REGISTRATION", "false"), default=False):
            cfg.allow_public_department_registration = False
        cfg.registration_bootstrap_token = os.environ.get(
            "SRAMS_REGISTRATION_BOOTSTRAP_TOKEN", ""
        ).strip()
        return cfg
