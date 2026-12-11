"""
Database bootstrap utility:  python backend/init_db.py

* Creates the `srams_db` database in MySQL if it does not exist (never drops or alters anything else).
* Creates any missing SRAMS tables (`departments`, `administrators`, `department_id_counters`).
Uses the DB_* settings from backend/.env.
"""

import logging
import os
import re
import sys
import argparse

if sys.platform == "win32":
    os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT_RUNTIME", "1")

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL

from app.config import build_database_connect_args, build_database_url
from app.database import Database
from app.schema_safety import require_schema_bootstrap_enabled, schema_bootstrap_enabled

logger = logging.getLogger("srams.init_db")


def apply_incremental_migrations(engine) -> None:
    """
    Idempotent, additive schema upgrades for tables that already exist
    (`create_all` only creates missing tables, it never adds columns).
    Mirrors migrations/004_engineer_registration_hardening.sql. Never drops data.
    """
    require_schema_bootstrap_enabled("Incremental schema migration helper")
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    dialect = engine.dialect.name
    with engine.begin() as conn:
        if "engineers" in tables:
            columns = {c["name"] for c in insp.get_columns("engineers")}
            if "other_qualification" not in columns:
                position = " AFTER `qualification`" if dialect == "mysql" else ""
                conn.execute(
                    text(
                        "ALTER TABLE engineers ADD COLUMN other_qualification "
                        f"VARCHAR(150) NULL{position}"
                    )
                )
                logger.info("Added engineers.other_qualification column")

            if "engineer_sequence_counters" in tables or "engineer_sequence_counters" in set(
                inspect(conn).get_table_names()
            ):
                ignore = "INSERT IGNORE" if dialect == "mysql" else "INSERT OR IGNORE"
                conn.execute(
                    text(
                        f"{ignore} INTO engineer_sequence_counters (department_id, last_sequence) "
                        "SELECT department_id, MAX(department_sequence) FROM engineers "
                        "GROUP BY department_id"
                    )
                )

        if "inspections" in tables:
            insp_cols = {c["name"] for c in insp.get_columns("inspections")}
            insp_uqs = {u["name"] for u in insp.get_unique_constraints("inspections")}
            insp_idxs = {ix["name"] for ix in insp.get_indexes("inspections")}

            if "assignment_id" not in insp_cols:
                position = " AFTER `inspection_id`" if dialect == "mysql" else ""
                conn.execute(
                    text(
                        "ALTER TABLE inspections ADD COLUMN assignment_id "
                        f"VARCHAR(32) NULL{position}"
                    )
                )
                logger.info("Added inspections.assignment_id column")

            if "submitted_assignment_key" not in insp_cols:
                position = " AFTER `assignment_id`" if dialect == "mysql" else ""
                conn.execute(
                    text(
                        "ALTER TABLE inspections ADD COLUMN submitted_assignment_key "
                        f"VARCHAR(32) NULL{position}"
                    )
                )
                logger.info("Added inspections.submitted_assignment_key column")

            if "ix_inspections_assignment_id" not in insp_idxs:
                conn.execute(
                    text(
                        "CREATE INDEX ix_inspections_assignment_id "
                        "ON inspections (assignment_id)"
                    )
                )

            if "uq_inspections_submitted_assignment" not in insp_uqs:
                conn.execute(
                    text(
                        "CREATE UNIQUE INDEX uq_inspections_submitted_assignment "
                        "ON inspections (submitted_assignment_key)"
                    )
                )

            if dialect == "mysql" and "inspection_assignments" in tables:
                assignment_fks = [
                    fk
                    for fk in insp.get_foreign_keys("inspections")
                    if "assignment_id" in (fk.get("constrained_columns") or [])
                ]
                expected_assignment_fk = any(
                    fk.get("constrained_columns") == ["assignment_id"]
                    and fk.get("referred_table") == "inspection_assignments"
                    and fk.get("referred_columns") == ["assignment_id"]
                    and str((fk.get("options") or {}).get("ondelete", "")).upper() == "SET NULL"
                    and str((fk.get("options") or {}).get("onupdate", "")).upper() == "CASCADE"
                    for fk in assignment_fks
                )
                if assignment_fks and not expected_assignment_fk:
                    raise RuntimeError(
                        "inspections.assignment_id has an incompatible foreign key; "
                        "review the existing constraint before schema bootstrap."
                    )
                if not assignment_fks:
                    conn.execute(
                        text(
                            "ALTER TABLE inspections ADD CONSTRAINT fk_inspections_assignment_id "
                            "FOREIGN KEY (assignment_id) REFERENCES inspection_assignments (assignment_id) "
                            "ON DELETE SET NULL ON UPDATE CASCADE"
                        )
                    )

        if "road_segments" in tables:
            seg_cols = {c["name"] for c in insp.get_columns("road_segments")}
            seg_idxs = {ix["name"] for ix in insp.get_indexes("road_segments")}
            if "road_id" not in seg_cols:
                col_spec = (
                    "VARCHAR(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL AFTER `segment_id`"
                    if dialect == "mysql"
                    else "VARCHAR(36) NULL"
                )
                conn.execute(
                    text(f"ALTER TABLE road_segments ADD COLUMN road_id {col_spec}")
                )
                logger.info("Added road_segments.road_id column")
            if "ix_road_segments_road_id" not in seg_idxs:
                conn.execute(
                    text("CREATE INDEX ix_road_segments_road_id ON road_segments (road_id)")
                )
            if dialect == "mysql" and "road_corridors" in set(inspect(conn).get_table_names()):
                seg_fks = {fk.get("name") for fk in insp.get_foreign_keys("road_segments")}
                if "fk_road_segments_road_corridor" not in seg_fks:
                    conn.execute(
                        text(
                            "ALTER TABLE road_segments ADD CONSTRAINT fk_road_segments_road_corridor "
                            "FOREIGN KEY (road_id) REFERENCES road_corridors (road_id) "
                            "ON DELETE SET NULL ON UPDATE CASCADE"
                        )
                    )


def inspect_pending_migrations(url=None, connect_args=None) -> dict:
    """
    Read-only preflight checking which portal/GIS tables exist and remain pending in DB.
    Never executes DDL.
    """
    portal_tables = (
        ("002_admin_sessions.sql", "admin_sessions"),
        ("003_engineers.sql", "engineers"),
        ("004_engineer_registration_hardening.sql", "engineer_sequence_counters"),
        ("005_engineer_sessions.sql", "engineer_sessions"),
        ("006_inspections.sql", "inspection_id_counters"),
        ("006_inspections.sql", "inspections"),
        ("006_inspections.sql", "inspection_damage_types"),
        ("006_inspections.sql", "inspection_safety_hazards"),
        ("006_inspections.sql", "inspection_photographs"),
        ("007_inspection_assignments.sql", "assignment_id_counters"),
        ("007_inspection_assignments.sql", "inspection_assignments"),
        ("007_inspection_assignments.sql", "notifications"),
        ("007_inspection_assignments.sql", "assignment_activity_history"),
        ("014_osm_ingestion_staging.sql", "osm_ingestion_batches"),
        ("015_road_corridors.sql", "road_corridors"),
    )
    url = url or build_database_url()
    if url is None:
        return {"configured": False, "existing_tables": [], "missing_portal_tables": []}

    if connect_args is None and str(url).startswith("mysql"):
        connect_args = build_database_connect_args()

    engine_kwargs = {"pool_pre_ping": True, "future": True}
    if connect_args:
        engine_kwargs["connect_args"] = dict(connect_args)

    engine = create_engine(url, **engine_kwargs)
    try:
        insp = inspect(engine)
        existing = sorted(insp.get_table_names())
        existing_set = set(existing)
        missing = [
            {"migration": mig, "table": tbl}
            for mig, tbl in portal_tables
            if tbl not in existing_set
        ]
        return {
            "configured": True,
            "existing_tables": existing,
            "missing_tables": missing,
        }
    finally:
        engine.dispose()


def verify_mysql_connectivity(url=None, connect_args=None) -> dict:
    """
    Verify MySQL server connectivity and key InnoDB variables without exposing credentials.
    Never includes usernames, passwords, URLs, or raw driver error text in its return value.
    """
    url = url or build_database_url()
    if url is None:
        return {"configured": False, "connected": False, "reason": "DATABASE_NOT_CONFIGURED"}

    db_name = url.database or "srams_db"
    if not str(url).startswith("mysql"):
        return {
            "configured": True,
            "dialect": url.get_backend_name(),
            "connected": False,
            "reason": "NON_MYSQL_URL",
        }

    if connect_args is None:
        connect_args = build_database_connect_args()
    server_url: URL = url.set(database=None)
    engine_kwargs = {"pool_pre_ping": True, "future": True}
    if connect_args:
        engine_kwargs["connect_args"] = dict(connect_args)
    server_engine = create_engine(server_url, **engine_kwargs)
    try:
        with server_engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT VERSION(), @@innodb_file_per_table, @@innodb_directories, @@datadir"
                )
            ).one()
            db_exists = bool(
                conn.execute(
                    text(
                        "SELECT 1 FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = :db_name"
                    ),
                    {"db_name": db_name},
                ).scalar()
            )
            table_count = 0
            if db_exists:
                table_count = int(
                    conn.execute(
                        text(
                            "SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = :db_name"
                        ),
                        {"db_name": db_name},
                    ).scalar_one()
                )
        return {
            "configured": True,
            "connected": True,
            "mysql_version": str(row[0]),
            "innodb_file_per_table": int(row[1]),
            "innodb_directories": str(row[2] or ""),
            "datadir": str(row[3] or ""),
            "target_database": db_name,
            "target_database_exists": db_exists,
            "existing_table_count": table_count,
        }
    except Exception as exc:
        orig_args = getattr(getattr(exc, "orig", None), "args", None) or ()
        mysql_errno = orig_args[0] if orig_args and isinstance(orig_args[0], int) else None
        return {
            "configured": True,
            "connected": False,
            "error_type": type(exc).__name__,
            "mysql_errno": mysql_errno,
        }
    finally:
        server_engine.dispose()


def ensure_mysql_database_and_tables(url=None, connect_args=None) -> bool:
    require_schema_bootstrap_enabled("Database bootstrap and incremental initialization")
    url = url or build_database_url()
    if url is None:
        return False

    if connect_args is None:
        connect_args = build_database_connect_args()

    if not str(url).startswith("mysql"):
        db = Database(url)
        db.create_all()
        apply_incremental_migrations(db.engine)
        db.engine.dispose()
        return True

    db_name = url.database or "srams_db"
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", db_name):
        raise ValueError("DB_NAME may contain only letters, digits and underscores.")

    server_url: URL = url.set(database="")
    engine_kwargs = {"connect_args": dict(connect_args)} if connect_args else {}
    server_engine = create_engine(server_url, **engine_kwargs)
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

    database = Database(url, connect_args=connect_args)
    try:
        database.create_all()
        apply_incremental_migrations(database.engine)
    finally:
        database.engine.dispose()
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Explicitly initialize the SRAMS database schema.")
    parser.add_argument(
        "--confirm-schema-bootstrap",
        action="store_true",
        help="Acknowledge that this command creates missing schema and applies incremental DDL.",
    )
    args = parser.parse_args(argv)
    if not schema_bootstrap_enabled():
        print(
            "Schema bootstrap is disabled by SRAMS_AUTO_SCHEMA_BOOTSTRAP. "
            "No database connection or schema operation was attempted."
        )
        return 3
    if not args.confirm_schema_bootstrap:
        print(
            "This command can create a database, create tables, and apply incremental DDL. "
            "Re-run with --confirm-schema-bootstrap only for an approved target."
        )
        return 3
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
        "(tables: departments, administrators, department_id_counters, admin_sessions, "
        "engineers, engineer_sequence_counters, engineer_sessions, inspections, "
        "inspection_id_counters, inspection_damage_types, inspection_safety_hazards, "
        "inspection_photographs, assignment_id_counters, inspection_assignments, "
        "notifications, assignment_activity_history)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
