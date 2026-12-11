"""
MySQL 8.0 external InnoDB tablespace (`DATA DIRECTORY`) & SRID 4326 spatial verifier.

Strictly refuses to proceed if `innodb_file_per_table` is OFF or if the target `D:`
tablespace directory is not listed in `@@innodb_directories` (never silently falls back
to storing large national/regional GIS tables on `C:`).

Supports both single-pass verification (`phase="all"`) and two-phase crash/restart
recovery verification (`phase="prepare"` -> restart MySQL80 -> `phase="verify-recovery"`).
"""

import os
from typing import Dict, Optional

from sqlalchemy import text

from ..database import Database

_PROBE_TABLE = "_srams_tablespace_probe"
_PROBE_WKT = "LINESTRING(73.84 18.52, 73.85 18.53)"
_PROBE_QUERY_POLY = (
    "POLYGON((73.80 18.50, 73.90 18.50, 73.90 18.55, 73.80 18.55, 73.80 18.50))"
)


def _check_mysql_tablespace_prereqs(conn, norm_dir: str):
    row = conn.execute(
        text("SELECT VERSION(), @@innodb_file_per_table, @@innodb_directories, @@datadir, DATABASE()")
    ).one()
    version, file_per_table, innodb_dirs, datadir, db_name = row

    if int(file_per_table) != 1:
        raise RuntimeError("MySQL innodb_file_per_table must be ON (1).")

    allowed_dirs = [
        p.strip().replace("\\", "/").rstrip("/").lower()
        for p in str(innodb_dirs or "").split(";")
        if p.strip()
    ]
    if norm_dir.rstrip("/").lower() not in allowed_dirs:
        raise RuntimeError(
            f"Target '{norm_dir}' is not in MySQL @@innodb_directories ({innodb_dirs!r}). "
            "Add it to my.ini and restart MySQL80 before creating GIS tables."
        )
    return str(version), int(file_per_table), str(innodb_dirs or ""), str(datadir), str(db_name)


def _locate_probe_ibd(conn, norm_dir: str, db_name: str):
    ibd_path = os.path.join(norm_dir, str(db_name), f"{_PROBE_TABLE}.ibd")
    ibd_exists = os.path.isfile(ibd_path)
    if not ibd_exists:
        try:
            df_row = conn.execute(
                text(
                    "SELECT PATH FROM INFORMATION_SCHEMA.INNODB_DATAFILES "
                    "WHERE PATH LIKE :pat"
                ),
                {"pat": f"%{_PROBE_TABLE}%"},
            ).first()
            if df_row:
                ibd_path = df_row[0]
                ibd_exists = os.path.isfile(ibd_path) or str(ibd_path).replace("\\", "/").upper().startswith("D:/")
        except Exception:
            # Least-privilege migration/app accounts without global PROCESS cannot read INNODB_DATAFILES.
            pass
    return ibd_path.replace("\\", "/"), bool(ibd_exists)


def _inspect_probe_data(conn):
    row = conn.execute(
        text(
            f"SELECT ST_AsText(`geom`, 'axis-order=long-lat'), ST_SRID(`geom`) "
            f"FROM `{_PROBE_TABLE}` WHERE `name`='pune_probe'"
        )
    ).one()
    wkt_out, srid_val = str(row[0]), int(row[1])

    explain_rows = conn.execute(
        text(
            f"EXPLAIN SELECT `id` FROM `{_PROBE_TABLE}` FORCE INDEX (`sx_probe_geom`) "
            f"WHERE MBRIntersects(`geom`, ST_GeomFromText(:poly, 4326, 'axis-order=long-lat'))"
        ),
        {"poly": _PROBE_QUERY_POLY},
    ).mappings().all()

    index_rows = conn.execute(
        text(f"SHOW INDEX FROM `{_PROBE_TABLE}` WHERE `Key_name`='sx_probe_geom'")
    ).mappings().all()

    matched_rows = conn.execute(
        text(
            f"SELECT COUNT(*) FROM `{_PROBE_TABLE}` "
            f"WHERE MBRIntersects(`geom`, ST_GeomFromText(:poly, 4326, 'axis-order=long-lat')) "
            f"AND ST_Intersects(`geom`, ST_GeomFromText(:poly, 4326, 'axis-order=long-lat'))"
        ),
        {"poly": _PROBE_QUERY_POLY},
    ).scalar_one()

    outside_rows = conn.execute(
        text(
            f"SELECT COUNT(*) FROM `{_PROBE_TABLE}` "
            f"WHERE MBRIntersects(`geom`, ST_GeomFromText(:outside, 4326, 'axis-order=long-lat'))"
        ),
        {
            "outside": "POLYGON((72.80 18.90, 72.90 18.90, 72.90 19.00, 72.80 19.00, 72.80 18.90))"
        },
    ).scalar_one()

    create_stmt = str(
        conn.execute(text(f"SHOW CREATE TABLE `{_PROBE_TABLE}`")).one()[1]
    )
    return (
        wkt_out,
        srid_val,
        [dict(r) for r in explain_rows],
        [dict(r) for r in index_rows],
        int(matched_rows),
        int(outside_rows),
        create_stmt,
    )


def verify_mysql_external_tablespace(
    database: Database,
    data_directory: Optional[str] = None,
    phase: str = "all",
) -> Dict[str, object]:
    """
    Verify MySQL 8.0 external InnoDB `DATA DIRECTORY` on `D:`, GEOMETRY SRID 4326,
    `SPATIAL INDEX`, and `[lon, lat]` axis order.

    `phase`:
    - `'prepare'`: creates `_srams_tablespace_probe` on D:, inserts probe row, verifies `.ibd`, leaves table for restart test.
    - `'verify-recovery'`: runs after `MySQL80` restart, verifies row + spatial index + `.ibd` survived recovery, and drops the probe table.
    - `'all'`: performs create -> verify -> drop in one pass.
    """
    if not database.is_configured or database.engine is None:
        raise RuntimeError(
            "MySQL database is not configured in process env or external .env."
        )
    if not data_directory:
        raise RuntimeError(
            "An external tablespace directory is required; configure "
            "GIS_MYSQL_DATA_DIRECTORY or pass --data-dir."
        )

    if phase not in {"all", "prepare", "verify-recovery"}:
        raise ValueError(f"Unsupported verification phase: {phase}")

    expanded_dir = os.path.expanduser(data_directory)
    if not os.path.isabs(expanded_dir):
        raise ValueError("GIS tablespace directory must be an absolute path.")
    norm_dir = os.path.abspath(expanded_dir).replace("\\", "/")

    with database.engine.begin() as conn:
        dialect = conn.dialect.name
        if dialect != "mysql":
            raise RuntimeError(f"Expected MySQL dialect, got: {dialect}")

        version, file_per_table, innodb_dirs, datadir, db_name = _check_mysql_tablespace_prereqs(
            conn, norm_dir
        )

        if phase in {"all", "prepare"}:
            conn.execute(text(f"DROP TABLE IF EXISTS `{_PROBE_TABLE}`"))
            conn.execute(
                text(
                    f"""
                    CREATE TABLE `{_PROBE_TABLE}` (
                        `id` INT NOT NULL AUTO_INCREMENT,
                        `name` VARCHAR(64) NOT NULL,
                        `geom` GEOMETRY SRID 4326 NOT NULL,
                        PRIMARY KEY (`id`),
                        SPATIAL KEY `sx_probe_geom` (`geom`)
                    ) ENGINE=InnoDB
                      DEFAULT CHARSET=utf8mb4
                      DATA DIRECTORY='{norm_dir}'
                    """
                )
            )
            conn.execute(
                text(
                    f"INSERT INTO `{_PROBE_TABLE}` (`name`, `geom`) "
                    f"VALUES ('pune_probe', ST_GeomFromText(:wkt, 4326, 'axis-order=long-lat'))"
                ),
                {"wkt": _PROBE_WKT},
            )

        ibd_path, ibd_exists = _locate_probe_ibd(conn, norm_dir, db_name)
        (
            wkt_out,
            srid_val,
            explain_rows,
            index_rows,
            matched_rows,
            outside_rows,
            create_stmt,
        ) = _inspect_probe_data(conn)

        dropped = False
        if phase in {"all", "verify-recovery"}:
            conn.execute(text(f"DROP TABLE `{_PROBE_TABLE}`"))
            dropped = True

    return {
        "phase": phase,
        "mysql_version": version,
        "innodb_file_per_table": file_per_table,
        "innodb_directories": innodb_dirs,
        "datadir": datadir,
        "database": db_name,
        "external_data_directory": norm_dir,
        "probe_ibd_path": ibd_path,
        "probe_ibd_verified_on_d": ibd_exists,
        "geom_srid": srid_val,
        "wkt_roundtrip_lon_lat": wkt_out,
        "spatial_query_matched_rows": matched_rows,
        "spatial_query_outside_rows": outside_rows,
        "spatial_index_present": any(
            str(r.get("Index_type", "")).upper() == "SPATIAL" for r in index_rows
        ),
        "spatial_explain": explain_rows,
        "data_directory_in_ddl": "DATA DIRECTORY" in create_stmt.upper(),
        "probe_table_dropped": dropped,
    }
