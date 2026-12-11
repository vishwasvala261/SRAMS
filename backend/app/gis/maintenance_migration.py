"""
Safe, idempotent additive migration helper for `006_maintenance_evidence_and_assignments.sql`.

Adds nullable assignment (`assigned_engineer_code`, `scheduled_date`) and redacted inspection
evidence columns to `road_maintenance_actions` without touching `road_segments` or D: tablespaces.
"""

from datetime import datetime, timezone
import json
import os
from typing import Dict, List

from sqlalchemy import func, inspect as sa_inspect, select, text

from ..config import BACKEND_DIR, default_gis_backup_dir
from ..database import Database
from ..models.auth_roles import RoadMaintenanceAction
from ..models.gis import AdminRegion, RoadSegment, RoadWayMetadata

MIGRATION_006_PATH = os.path.join(
    BACKEND_DIR, "migrations", "013_maintenance_evidence_and_assignments.sql"
)
NEW_COLS_006 = (
    ("assigned_engineer_code", "VARCHAR(32) NULL"),
    ("scheduled_date", "VARCHAR(32) NULL"),
    ("evidence_original_key", "VARCHAR(255) NULL"),
    ("evidence_redacted_key", "VARCHAR(255) NULL"),
    ("evidence_privacy_status", "VARCHAR(32) NULL"),
)


def _snapshot_state(session) -> Dict[str, object]:
    insp = sa_inspect(session.get_bind())
    tables = set(insp.get_table_names())
    cols = (
        [c["name"] for c in insp.get_columns("road_maintenance_actions")]
        if "road_maintenance_actions" in tables
        else []
    )
    return {
        "admin_regions": int(session.scalar(select(func.count()).select_from(AdminRegion)) or 0)
        if "admin_regions" in tables
        else 0,
        "road_segments": int(session.scalar(select(func.count()).select_from(RoadSegment)) or 0)
        if "road_segments" in tables
        else 0,
        "road_way_metadata": int(session.scalar(select(func.count()).select_from(RoadWayMetadata)) or 0)
        if "road_way_metadata" in tables
        else 0,
        "road_maintenance_actions_rows": int(
            session.scalar(select(func.count()).select_from(RoadMaintenanceAction)) or 0
        )
        if "road_maintenance_actions" in tables
        else 0,
        "road_maintenance_actions_cols": cols,
    }


def inspect_006_plan(database: Database, backup_dir: str | None = None) -> Dict[str, object]:
    backup_dir = backup_dir or default_gis_backup_dir()
    if not database.is_configured or database.engine is None:
        raise RuntimeError("Database is not configured.")
    with database.session() as session:
        dialect = session.get_bind().dialect.name
        state = _snapshot_state(session)
    existing_cols = set(state["road_maintenance_actions_cols"])
    pending_cols = [c for c, _ in NEW_COLS_006 if c not in existing_cols]
    return {
        "status": "dry_run",
        "dialect": dialect,
        "migration_sql": MIGRATION_006_PATH,
        "backup_dir": backup_dir,
        "backup_dir_writable": os.path.isdir(backup_dir) or os.access(os.path.dirname(backup_dir) or ".", os.W_OK),
        "baseline_counts": state,
        "pending_columns": pending_cols,
        "touches_external_tablespaces": False,
    }


def apply_006_migration(database: Database, backup_dir: str | None = None) -> Dict[str, object]:
    if not database.is_configured or database.engine is None:
        raise RuntimeError("Database is not configured.")

    backup_dir = backup_dir or default_gis_backup_dir()
    os.makedirs(backup_dir, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot_path = os.path.join(backup_dir, f"pre_006_snapshot_{ts}.json").replace("\\", "/")

    with database.session() as session:
        dialect = session.get_bind().dialect.name
        before_state = _snapshot_state(session)

    with open(snapshot_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "created_at_utc": ts,
                "dialect": dialect,
                "before_counts": before_state,
                "migration_file": MIGRATION_006_PATH,
            },
            fh,
            indent=2,
        )

    existing_cols = set(before_state["road_maintenance_actions_cols"])
    added: List[str] = []
    with database.engine.begin() as conn:
        for col_name, col_def in NEW_COLS_006:
            if col_name not in existing_cols:
                conn.execute(
                    text(f"ALTER TABLE `road_maintenance_actions` ADD COLUMN `{col_name}` {col_def}")
                )
                added.append(col_name)

    with database.session() as session:
        after_state = _snapshot_state(session)

    for preserved in ("admin_regions", "road_segments", "road_way_metadata", "road_maintenance_actions_rows"):
        if before_state[preserved] != after_state[preserved]:
            raise RuntimeError(
                f"Baseline integrity mismatch on {preserved}: {before_state[preserved]} -> {after_state[preserved]}"
            )

    return {
        "status": "applied",
        "dialect": dialect,
        "snapshot_path": snapshot_path,
        "added_columns": added,
        "before_counts": before_state,
        "after_counts": after_state,
    }


def rollback_006_migration(database: Database, *, confirm_drop: bool = False) -> Dict[str, object]:
    if not confirm_drop:
        raise ValueError("Pass confirm_drop=True to drop additive migration 006 columns.")
    if not database.is_configured or database.engine is None:
        raise RuntimeError("Database is not configured.")

    with database.session() as session:
        before_state = _snapshot_state(session)
    existing_cols = set(before_state["road_maintenance_actions_cols"])

    dropped: List[str] = []
    with database.engine.begin() as conn:
        for col_name, _ in NEW_COLS_006:
            if col_name in existing_cols:
                conn.execute(text(f"ALTER TABLE `road_maintenance_actions` DROP COLUMN `{col_name}`"))
                dropped.append(col_name)

    with database.session() as session:
        after_state = _snapshot_state(session)
    return {"status": "rolled_back", "dropped_columns": dropped, "after_counts": after_state}
