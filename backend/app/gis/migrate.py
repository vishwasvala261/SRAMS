"""
Safe MySQL migration runner for GIS schema (`002` + `003`) with external `D:` tablespace enforcement.
"""

import os
import re
from typing import Dict, List

from sqlalchemy import text

from ..config import BACKEND_DIR
from ..database import Database
from .mysql_tablespace import _check_mysql_tablespace_prereqs

MIGRATIONS_DIR = os.path.join(BACKEND_DIR, "migrations")
_EXTERNAL_TABLESPACE_TABLES = ("admin_regions", "road_segments", "road_segment_sources")


def _inject_external_data_directory(sql_text: str, data_directory: str) -> str:
    """Attach `DATA DIRECTORY='<norm_dir>'` to large GIS tables in migration 002 DDL."""
    expanded_dir = os.path.expanduser(data_directory)
    if not os.path.isabs(expanded_dir):
        raise ValueError("External tablespace directory must be an absolute path.")
    norm_dir = os.path.abspath(expanded_dir).replace("\\", "/")
    norm_dir = norm_dir.replace("'", "''")

    out = sql_text
    for tbl in _EXTERNAL_TABLESPACE_TABLES:
        pattern = re.compile(
            rf"(CREATE TABLE IF NOT EXISTS `{tbl}`[\s\S]*?\)\s*ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci)(;)",
            re.IGNORECASE,
        )
        out = pattern.sub(rf"\1 DATA DIRECTORY='{norm_dir}'\2", out, count=1)
    return out


def _split_sql_statements(sql_text: str) -> List[str]:
    stmts: List[str] = []
    buf: List[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        if stripped.upper().startswith("USE ") and stripped.endswith(";"):
            continue
        buf.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(buf).strip()
            if stmt:
                stmts.append(stmt[:-1].strip())
            buf.clear()
    tail = "\n".join(buf).strip()
    if tail:
        stmts.append(tail.rstrip(";").strip())
    return [s for s in stmts if s]


def apply_gis_mysql_migrations(
    database: Database,
    data_directory: str = "",
) -> Dict[str, object]:
    """
    Safely execute `002_national_gis_schema.sql` and `003_regional_activation.sql` against MySQL,
    placing `admin_regions`, `road_segments`, and `road_segment_sources` on `data_directory` when set.
    """
    if not database.is_configured or database.engine is None:
        raise RuntimeError(
            "MySQL database is not configured in process env or external .env."
        )

    sql_002_path = os.path.join(MIGRATIONS_DIR, "009_national_gis_schema.sql")
    sql_003_path = os.path.join(MIGRATIONS_DIR, "010_regional_activation.sql")
    with open(sql_002_path, "r", encoding="utf-8") as fh:
        sql_002 = fh.read()
    with open(sql_003_path, "r", encoding="utf-8") as fh:
        sql_003 = fh.read()

    if data_directory.strip():
        norm_dir = os.path.abspath(data_directory.strip()).replace("\\", "/")
        sql_002 = _inject_external_data_directory(sql_002, norm_dir)
    else:
        norm_dir = ""

    executed_002 = 0
    executed_003 = 0
    with database.engine.begin() as conn:
        if conn.dialect.name != "mysql":
            raise RuntimeError(f"Expected MySQL dialect, got: {conn.dialect.name}")
        if norm_dir:
            _check_mysql_tablespace_prereqs(conn, norm_dir)
        for stmt in _split_sql_statements(sql_002):
            conn.execute(text(stmt))
            executed_002 += 1
        for stmt in _split_sql_statements(sql_003):
            conn.execute(text(stmt))
            executed_003 += 1

        datafiles = []
        try:
            rows = conn.execute(
                text(
                    "SELECT TABLESPACE_NAME, FILE_NAME FROM INFORMATION_SCHEMA.FILES "
                    "WHERE FILE_NAME LIKE '%admin_regions%' OR FILE_NAME LIKE '%road_segment%'"
                )
            ).mappings().all()
            datafiles = [dict(r) for r in rows]
        except Exception:
            # Accounts without global PROCESS privilege inspect TABLE_OPTIONS & D: .ibd files instead.
            db_name = str(conn.execute(text("SELECT DATABASE()")).scalar_one() or "srams_db")
            trows = conn.execute(
                text(
                    "SELECT TABLE_NAME, CREATE_OPTIONS FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_SCHEMA = :db AND TABLE_NAME IN ('admin_regions', 'road_segments', 'road_segment_sources')"
                ),
                {"db": db_name},
            ).mappings().all()
            norm_dir = os.path.abspath(data_directory).replace("\\", "/") if data_directory.strip() else ""
            for tr in trows:
                tname = str(tr["TABLE_NAME"])
                ibd = os.path.join(norm_dir, db_name, f"{tname}.ibd").replace("\\", "/") if norm_dir else None
                datafiles.append(
                    {
                        "TABLE_NAME": tname,
                        "CREATE_OPTIONS": str(tr["CREATE_OPTIONS"] or ""),
                        "EXPECTED_D_IBD_PATH": ibd,
                        "IBD_EXISTS_ON_D": bool(ibd and os.path.isfile(ibd)),
                    }
                )

    return {
        "status": "applied",
        "executed_statements_002": executed_002,
        "executed_statements_003": executed_003,
        "external_data_directory": data_directory.strip() or None,
        "gis_datafiles": datafiles,
    }
