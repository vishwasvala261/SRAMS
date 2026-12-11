"""SRAMS backend entry point:  python backend/run.py"""

import logging
import os

from app import create_app
from app.config import build_database_url
from init_db import ensure_mysql_database_and_tables

logger = logging.getLogger("srams.runner")


def _bootstrap_schema_if_configured() -> None:
    auto_bootstrap = os.environ.get("SRAMS_AUTO_SCHEMA_BOOTSTRAP", "1").strip().lower()
    if auto_bootstrap in {"0", "false", "no"}:
        logger.info("SRAMS_AUTO_SCHEMA_BOOTSTRAP is disabled; skipping startup schema bootstrap.")
        return

    url = build_database_url()
    if url is None:
        logger.warning(
            "MySQL credentials (DB_USER / DB_PASSWORD) not yet set in backend/.env; "
            "location endpoints are active, department registration awaits MySQL credentials."
        )
        return
    try:
        ensure_mysql_database_and_tables(url)
        logger.info("Verified MySQL database and registration tables are ready.")
    except Exception:
        logger.exception("Failed to verify/initialize MySQL schema on startup.")


_bootstrap_schema_if_configured()
app = create_app()


def main() -> None:
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
