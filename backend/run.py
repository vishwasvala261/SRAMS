"""SRAMS backend entry point:  python backend/run.py"""

import logging
import os
import threading

from app import create_app
from app.config import build_database_url
from app.gis.mvt_service import prewarm_gis_caches
from init_db import ensure_mysql_database_and_tables, inspect_pending_migrations

logger = logging.getLogger("srams.runner")


def _bootstrap_schema_if_configured() -> None:
    url = build_database_url()
    if url is None:
        logger.warning(
            "MySQL credentials (DB_USER / DB_PASSWORD) not yet set in environment or external .env; "
            "location endpoints are active, database persistence awaits credentials."
        )
        return
    try:
        auto_create = os.environ.get("SRAMS_AUTO_CREATE_TABLES", "").strip().lower() in {
            "1",
            "true",
            "yes",
        }
        if auto_create:
            ensure_mysql_database_and_tables(url)
            logger.info("Verified and synced MySQL database tables cleanly.")
        else:
            preflight = inspect_pending_migrations(url)
            missing = preflight.get("missing_portal_tables") or []
            if missing:
                logger.info(
                    "MySQL read-only preflight: %d existing tables verified; %d portal tables "
                    "await explicit migration approval (run init_db.py after approval).",
                    len(preflight.get("existing_tables") or []),
                    len(missing),
                )
            else:
                logger.info("Verified MySQL database and SRAMS portal/GIS tables are ready.")
    except Exception as exc:
        logger.error("Failed to verify MySQL schema on startup: %s", type(exc).__name__)


_bootstrap_schema_if_configured()
app = create_app()


def main() -> None:
    db = app.extensions.get("srams", {}).get("database")
    if db is not None and db.is_configured:
        threading.Thread(
            target=prewarm_gis_caches,
            args=(db,),
            name="srams-gis-prewarm",
            daemon=True,
        ).start()
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
