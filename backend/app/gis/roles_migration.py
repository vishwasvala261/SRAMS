"""
Safe, idempotent additive migration helper for `005_roles_inspections_and_tokens.sql`.

Supports `--dry-run`, `--apply` (with pre-apply verification snapshot), and `--rollback`
(which strictly drops only the 3 newly added operational tables without touching GIS/road data).
"""

import json
import os
from datetime import datetime, timezone
from typing import Dict

from sqlalchemy import func, inspect as sa_inspect, select, text

from ..config import BACKEND_DIR, default_gis_backup_dir
from ..database import Database
from ..models.auth_roles import CivilEngineer, RevokedAuthToken, RoadMaintenanceAction
from ..models.gis import AdminRegion, RoadSegment, RoadWayMetadata
from .migrate import _split_sql_statements

MIGRATION_005_PATH = os.path.join(BACKEND_DIR, "migrations", "012_roles_inspections_and_tokens.sql")
NEW_TABLES_005 = ("road_maintenance_actions", "civil_engineers", "revoked_auth_tokens")


def _snapshot_counts(session) -> Dict[str, object]:
    insp = sa_inspect(session.get_bind())
    existing_tables = sorted(insp.get_table_names())
    counts: Dict[str, object] = {
        "admin_regions": int(session.scalar(select(func.count()).select_from(AdminRegion)) or 0)
        if "admin_regions" in existing_tables
        else 0,
        "road_segments": int(session.scalar(select(func.count()).select_from(RoadSegment)) or 0)
        if "road_segments" in existing_tables
        else 0,
        "road_way_metadata": int(session.scalar(select(func.count()).select_from(RoadWayMetadata)) or 0)
        if "road_way_metadata" in existing_tables
        else 0,
    }
    for tbl in NEW_TABLES_005:
        counts[f"has_{tbl}"] = tbl in existing_tables
    return counts


def inspect_005_plan(database: Database, backup_dir: str | None = None) -> Dict[str, object]:
    backup_dir = backup_dir or default_gis_backup_dir()
    if not database.is_configured or database.engine is None:
        raise RuntimeError("Database is not configured.")
    with database.session() as session:
        dialect = session.get_bind().dialect.name
        counts = _snapshot_counts(session)
    return {
        "status": "dry_run",
        "dialect": dialect,
        "migration_sql": MIGRATION_005_PATH,
        "backup_dir": backup_dir,
        "backup_dir_writable": os.path.isdir(backup_dir) or os.access(os.path.dirname(backup_dir) or ".", os.W_OK),
        "baseline_counts": counts,
        "planned_tables": list(NEW_TABLES_005),
        "touches_external_tablespaces": False,
    }


def apply_005_migration(database: Database, backup_dir: str | None = None) -> Dict[str, object]:
    if not database.is_configured or database.engine is None:
        raise RuntimeError("Database is not configured.")

    backup_dir = backup_dir or default_gis_backup_dir()
    os.makedirs(backup_dir, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot_path = os.path.join(backup_dir, f"pre_005_snapshot_{ts}.json").replace("\\", "/")

    with database.session() as session:
        dialect = session.get_bind().dialect.name
        before_counts = _snapshot_counts(session)

    with open(snapshot_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "created_at_utc": ts,
                "dialect": dialect,
                "before_counts": before_counts,
                "migration_file": MIGRATION_005_PATH,
            },
            fh,
            indent=2,
        )

    if dialect == "mysql":
        with open(MIGRATION_005_PATH, "r", encoding="utf-8") as fh:
            sql_text = fh.read()
        with database.engine.begin() as conn:
            for stmt in _split_sql_statements(sql_text):
                conn.execute(text(stmt))
    else:
        for model in (RevokedAuthToken, CivilEngineer, RoadMaintenanceAction):
            model.__table__.create(bind=database.engine, checkfirst=True)

    with database.session() as session:
        after_counts = _snapshot_counts(session)

    for preserved in ("admin_regions", "road_segments", "road_way_metadata"):
        if before_counts[preserved] != after_counts[preserved]:
            raise RuntimeError(
                f"Baseline integrity mismatch on {preserved}: {before_counts[preserved]} -> {after_counts[preserved]}"
            )

    return {
        "status": "applied",
        "dialect": dialect,
        "snapshot_path": snapshot_path,
        "before_counts": before_counts,
        "after_counts": after_counts,
    }


def rollback_005_migration(database: Database, *, confirm_drop: bool = False) -> Dict[str, object]:
    if not confirm_drop:
        raise ValueError("Pass confirm_drop=True to drop additive migration 005 tables.")
    if not database.is_configured or database.engine is None:
        raise RuntimeError("Database is not configured.")
    with database.engine.begin() as conn:
        for tbl in NEW_TABLES_005:
            conn.execute(text(f"DROP TABLE IF EXISTS `{tbl}`"))
    with database.session() as session:
        after_counts = _snapshot_counts(session)
    return {"status": "rolled_back", "dropped_tables": list(NEW_TABLES_005), "after_counts": after_counts}
