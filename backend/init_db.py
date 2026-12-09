"""
Database bootstrap utility:  python backend/init_db.py

* Creates the `srams_db` database in MySQL if it does not exist (never drops or alters anything else).
* Creates any missing SRAMS tables (`departments`, `administrators`, `department_id_counters`).
Uses the DB_* settings from backend/.env.
"""

import logging
import re
import sys

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from app.config import build_database_url
from app.database import Database

logger = logging.getLogger("srams.init_db")


def ensure_mysql_database_and_tables(url=None) -> bool:
    url = url or build_database_url()
    if url is None:
        return False

    if not str(url).startswith("mysql"):
        db = Database(url)
        db.create_all()
        db.engine.dispose()
        return True

    db_name = url.database or "srams_db"
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", db_name):
        raise ValueError("DB_NAME may contain only letters, digits and underscores.")

    server_url: URL = url.set(database="")
    server_engine = create_engine(server_url)
    try:
        with server_engine.connect() as conn:
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
            conn.commit()
    finally:
        server_engine.dispose()

    database = Database(url)
    try:
        database.create_all()
    finally:
        database.engine.dispose()
    return True


def main() -> int:
    url = build_database_url()
    if url is None:
        print(
            "Database is not configured. Set DB_USER and DB_PASSWORD in backend/.env "
            "(see backend/.env.example)."
        )
        return 1

    try:
        ensure_mysql_database_and_tables(url)
    except Exception as exc:
        print(f"Could not connect to or initialize MySQL: {type(exc).__name__}")
        return 2

    db_name = getattr(url, "database", None) or "srams_db"
    print(
        f"Database '{db_name}' is ready "
        "(tables: departments, administrators, department_id_counters, admin_sessions)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
