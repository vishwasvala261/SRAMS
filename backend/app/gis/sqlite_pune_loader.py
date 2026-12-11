"""Idempotent, chunked SQLite-to-MySQL loader for the Pune PMC staging dataset."""

import argparse
import logging
import os
import sqlite3
from typing import Dict, List, Optional, Tuple
import uuid

from shapely import wkt as shapely_wkt
from shapely.geometry import MultiLineString
from sqlalchemy import text

from ..config import BACKEND_DIR, Config
from ..database import Database
from ..models.gis import generate_road_code

logger = logging.getLogger("srams.gis.sqlite_pune_loader")

DEFAULT_SQLITE_PATH = os.path.join(BACKEND_DIR, "pune_pmc_gis_staging.sqlite3")
DEFAULT_CHUNK_SIZE = 2000

_ROAD_SEGMENT_COLUMNS = (
    "segment_id",
    "segment_key",
    "road_name",
    "road_ref",
    "osm_way_ids",
    "primary_osm_way_id",
    "highway",
    "network_layer",
    "surface",
    "smoothness",
    "width_m",
    "lanes",
    "maxspeed",
    "oneway",
    "access",
    "bridge",
    "tunnel",
    "layer",
    "service_type",
    "geometry",
    "min_lon",
    "min_lat",
    "max_lon",
    "max_lat",
    "segment_length_m",
    "country_code",
    "country_region_id",
    "state_region_id",
    "district_region_id",
    "subdistrict_region_id",
    "municipality_region_id",
    "condition",
    "assessment_status",
    "report_count",
    "last_assessed_at",
    "maintenance_priority_score",
    "maintenance_priority",
    "geometry_version",
    "import_batch_id",
    "active",
    "created_at",
    "updated_at",
)

_ROAD_SEGMENT_SOURCE_COLUMNS = (
    "source_id",
    "segment_id",
    "source_type",
    "osm_way_id",
    "start_node_id",
    "end_node_id",
    "node_ids_json",
    "raw_tags_json",
    "import_batch_id",
    "created_at",
)


def _bulk_insert_ignore(
    mconn,
    table: str,
    columns: Tuple[str, ...],
    rows: List[Dict[str, object]],
    *,
    geom_col: Optional[str] = None,
    sub_batch: int = 500,
) -> None:
    if not rows:
        return
    cols_sql = ", ".join(f"`{col}`" for col in columns)
    for start in range(0, len(rows), sub_batch):
        batch = rows[start : start + sub_batch]
        params: Dict[str, object] = {}
        tuples_sql: List[str] = []
        for idx, row in enumerate(batch):
            placeholders: List[str] = []
            for col in columns:
                pname = f"p{idx}_{col}"
                params[pname] = row.get(col)
                if geom_col and col == geom_col:
                    placeholders.append(
                        f"ST_GeomFromText(:{pname}, 4326, 'axis-order=long-lat')"
                    )
                else:
                    placeholders.append(f":{pname}")
            tuples_sql.append("(" + ", ".join(placeholders) + ")")
        sql = f"INSERT IGNORE INTO `{table}` ({cols_sql}) VALUES " + ", ".join(tuples_sql)
        mconn.execute(text(sql), params)


def _open_readonly_sqlite(sqlite_path: str) -> sqlite3.Connection:
    abs_path = os.path.abspath(sqlite_path)
    if not os.path.isfile(abs_path):
        raise FileNotFoundError(f"SQLite staging dataset not found: {abs_path}")
    uri = f"file:///{abs_path.replace(os.sep, '/')}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if str(integrity).lower() != "ok":
        conn.close()
        raise RuntimeError(f"SQLite integrity_check failed: {integrity}")
    return conn


def _resolve_region_mapping(
    sqlite_conn: sqlite3.Connection, mysql_db: Database
) -> Tuple[Dict[str, Optional[str]], Dict[str, str]]:
    """Map SQLite admin_region UUIDs to existing live MySQL admin_regions UUIDs."""
    with mysql_db.session() as session:
        mysql_regions = session.execute(
            text("SELECT region_id, name, region_type, lgd_code FROM admin_regions")
        ).mappings().all()

    by_id = {str(r["region_id"]): dict(r) for r in mysql_regions}
    by_type_lgd = {
        (str(r["region_type"]), str(r["lgd_code"])): str(r["region_id"])
        for r in mysql_regions
        if r["lgd_code"]
    }
    by_type_name = {
        (str(r["region_type"]), str(r["name"]).strip().lower()): str(r["region_id"])
        for r in mysql_regions
    }

    sqlite_region_ids = set()
    for col in (
        "country_region_id",
        "state_region_id",
        "district_region_id",
        "subdistrict_region_id",
        "municipality_region_id",
    ):
        for (val,) in sqlite_conn.execute(
            f'SELECT DISTINCT "{col}" FROM road_segments WHERE "{col}" IS NOT NULL'
        ):
            sqlite_region_ids.add(str(val))

    mapping: Dict[str, Optional[str]] = {}
    summary: Dict[str, str] = {}
    for src_id in sorted(sqlite_region_ids):
        if src_id in by_id:
            mapping[src_id] = src_id
            summary[src_id] = f"exact:{src_id}"
            continue
        row = sqlite_conn.execute(
            "SELECT region_id, name, region_type, lgd_code FROM admin_regions WHERE region_id = ?",
            (src_id,),
        ).fetchone()
        if row is None:
            raise RuntimeError(f"SQLite region_id {src_id} missing from SQLite admin_regions.")
        rtype = str(row["region_type"])
        rname = str(row["name"]).strip().lower()
        rlgd = str(row["lgd_code"]) if row["lgd_code"] else None

        target_id = None
        if rlgd and (rtype, rlgd) in by_type_lgd:
            target_id = by_type_lgd[(rtype, rlgd)]
        elif (rtype, rname) in by_type_name:
            target_id = by_type_name[(rtype, rname)]

        if target_id is None and rtype in {"municipality", "district", "state"}:
            raise RuntimeError(
                f"Cannot map required {rtype} region '{row['name']}' ({src_id}) to MySQL admin_regions."
            )
        mapping[src_id] = target_id
        summary[src_id] = f"{row['name']} ({rtype}) -> {target_id or 'NULL'}"

    return mapping, summary


def load_pune_pmc_sqlite_to_mysql(
    mysql_db: Database,
    sqlite_path: str = DEFAULT_SQLITE_PATH,
    *,
    dry_run: bool = True,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> Dict[str, object]:
    """Safely load Pune PMC road_segments & road_segment_sources from SQLite into MySQL."""
    if not mysql_db.is_configured or mysql_db.engine is None:
        raise RuntimeError("Target MySQL database is not configured.")

    sconn = _open_readonly_sqlite(sqlite_path)
    try:
        region_map, region_summary = _resolve_region_mapping(sconn, mysql_db)
        total_segments = int(sconn.execute("SELECT COUNT(*) FROM road_segments").fetchone()[0])
        total_sources = int(
            sconn.execute("SELECT COUNT(*) FROM road_segment_sources").fetchone()[0]
        )
        batches = [
            dict(r)
            for r in sconn.execute("SELECT * FROM gis_import_batches").fetchall()
        ]

        with mysql_db.session() as session:
            existing_segments = int(
                session.execute(text("SELECT COUNT(*) FROM road_segments")).scalar() or 0
            )
            existing_sources = int(
                session.execute(text("SELECT COUNT(*) FROM road_segment_sources")).scalar() or 0
            )
            existing_batch_ids = {
                str(r[0])
                for r in session.execute(
                    text("SELECT import_batch_id FROM gis_import_batches")
                ).fetchall()
            }

        missing_batches = [
            b for b in batches if str(b["import_batch_id"]) not in existing_batch_ids
        ]

        if dry_run:
            return {
                "dry_run": True,
                "sqlite_path": os.path.abspath(sqlite_path),
                "sqlite_segments": total_segments,
                "sqlite_sources": total_sources,
                "mysql_existing_segments": existing_segments,
                "mysql_existing_sources": existing_sources,
                "missing_import_batches": len(missing_batches),
                "region_mapping": region_summary,
            }

        # 1. Insert missing gis_import_batches
        if missing_batches:
            with mysql_db.engine.begin() as mconn:
                for b in missing_batches:
                    mapped_region = (
                        region_map.get(str(b["region_id"]))
                        if b.get("region_id")
                        else None
                    )
                    mconn.execute(
                        text(
                            "INSERT IGNORE INTO gis_import_batches "
                            "(import_batch_id, source, source_url, source_version, file_checksum, "
                            "file_size_bytes, region_id, partition_key, processing_status, "
                            "total_objects, inserted_count, updated_count, archived_count, "
                            "error_count, checkpoint_json, notes, start_time, completion_time) "
                            "VALUES (:import_batch_id, :source, :source_url, :source_version, "
                            ":file_checksum, :file_size_bytes, :region_id, :partition_key, "
                            ":processing_status, :total_objects, :inserted_count, :updated_count, "
                            ":archived_count, :error_count, :checkpoint_json, :notes, :start_time, "
                            ":completion_time)"
                        ),
                        {**b, "region_id": mapped_region},
                    )

        # 2. Chunked idempotent insert of road_segments
        seg_select_sql = ", ".join(_ROAD_SEGMENT_COLUMNS)
        segments_processed = 0
        seg_cursor = sconn.execute(f"SELECT {seg_select_sql} FROM road_segments")
        while True:
            rows = seg_cursor.fetchmany(chunk_size)
            if not rows:
                break
            payload: List[Dict[str, object]] = []
            for r in rows:
                d = dict(r)
                for rcol in (
                    "country_region_id",
                    "state_region_id",
                    "district_region_id",
                    "subdistrict_region_id",
                    "municipality_region_id",
                ):
                    if d.get(rcol) is not None:
                        d[rcol] = region_map.get(str(d[rcol]))
                payload.append(d)
            with mysql_db.engine.begin() as mconn:
                _bulk_insert_ignore(
                    mconn,
                    "road_segments",
                    _ROAD_SEGMENT_COLUMNS,
                    payload,
                    geom_col="geometry",
                    sub_batch=500,
                )
            segments_processed += len(payload)

        # 3. Chunked idempotent insert of road_segment_sources
        src_select_sql = ", ".join(_ROAD_SEGMENT_SOURCE_COLUMNS)
        sources_processed = 0
        src_cursor = sconn.execute(f"SELECT {src_select_sql} FROM road_segment_sources")
        while True:
            rows = src_cursor.fetchmany(chunk_size)
            if not rows:
                break
            payload = [dict(r) for r in rows]
            with mysql_db.engine.begin() as mconn:
                _bulk_insert_ignore(
                    mconn,
                    "road_segment_sources",
                    _ROAD_SEGMENT_SOURCE_COLUMNS,
                    payload,
                    sub_batch=500,
                )
            sources_processed += len(payload)

        with mysql_db.session() as session:
            final_segments = int(
                session.execute(text("SELECT COUNT(*) FROM road_segments")).scalar() or 0
            )
            final_sources = int(
                session.execute(text("SELECT COUNT(*) FROM road_segment_sources")).scalar() or 0
            )

        return {
            "dry_run": False,
            "sqlite_segments": total_segments,
            "sqlite_sources": total_sources,
            "segments_processed": segments_processed,
            "sources_processed": sources_processed,
            "mysql_final_segments": final_segments,
            "mysql_final_sources": final_sources,
            "region_mapping": region_summary,
        }
    finally:
        sconn.close()


_CORRIDOR_COLUMNS = (
    "road_id",
    "road_code",
    "road_name",
    "region_id",
    "country_region_id",
    "state_region_id",
    "district_region_id",
    "subdistrict_region_id",
    "municipality_region_id",
    "source_system",
    "external_road_id",
    "road_type",
    "geometry",
    "min_lon",
    "min_lat",
    "max_lon",
    "max_lat",
    "active",
)


def backfill_corridors_bulk_mysql(mysql_db: Database, *, chunk_size: int = 2000) -> Dict[str, int]:
    """
    Fast bulk-SQL equivalent of `corridor_backfill.backfill_road_corridors` for remote MySQL.
    Reuses `generate_road_code` and `(source_system='osm', external_road_id)` grouping.
    """
    with mysql_db.session() as session:
        existing_corridors = {
            str(r["external_road_id"]): str(r["road_id"])
            for r in session.execute(
                text(
                    "SELECT external_road_id, road_id FROM road_corridors "
                    "WHERE source_system = 'osm' AND external_road_id IS NOT NULL"
                )
            ).mappings()
        }
        seg_rows = session.execute(
            text(
                "SELECT segment_id, primary_osm_way_id, road_name, highway, "
                "ST_AsText(geometry, 'axis-order=long-lat') AS geom_wkt, "
                "min_lon, min_lat, max_lon, max_lat, "
                "country_region_id, state_region_id, district_region_id, "
                "subdistrict_region_id, municipality_region_id "
                "FROM road_segments WHERE active = 1 AND road_id IS NULL "
                "AND primary_osm_way_id IS NOT NULL AND primary_osm_way_id > 0"
            )
        ).mappings().all()

    by_way: Dict[int, List[dict]] = {}
    for r in seg_rows:
        by_way.setdefault(int(r["primary_osm_way_id"]), []).append(dict(r))

    new_corridors: List[Dict[str, object]] = []
    segment_links: List[Tuple[str, str]] = []

    for wid, way_segs in by_way.items():
        ext_id = str(wid)
        road_id = existing_corridors.get(ext_id)
        if road_id is None:
            rep = way_segs[0]
            lines = []
            for s in way_segs:
                try:
                    g = shapely_wkt.loads(s["geom_wkt"])
                    if g.geom_type == "LineString":
                        lines.append(g)
                except Exception:
                    pass
            if len(lines) == 1:
                geom_wkt = lines[0].wkt
            elif len(lines) > 1:
                geom_wkt = MultiLineString(lines).wkt
            else:
                geom_wkt = rep["geom_wkt"]

            best_region = (
                rep["municipality_region_id"]
                or rep["subdistrict_region_id"]
                or rep["district_region_id"]
                or rep["state_region_id"]
                or rep["country_region_id"]
            )
            road_id = str(uuid.uuid4())
            new_corridors.append({
                "road_id": road_id,
                "road_code": generate_road_code(
                    source_system="osm", external_road_id=ext_id, road_id=road_id
                ),
                "road_name": next((s["road_name"] for s in way_segs if s["road_name"]), None),
                "region_id": best_region,
                "country_region_id": rep["country_region_id"],
                "state_region_id": rep["state_region_id"],
                "district_region_id": rep["district_region_id"],
                "subdistrict_region_id": rep["subdistrict_region_id"],
                "municipality_region_id": rep["municipality_region_id"],
                "source_system": "osm",
                "external_road_id": ext_id,
                "road_type": rep["highway"],
                "geometry": geom_wkt,
                "min_lon": min(float(s["min_lon"]) for s in way_segs),
                "min_lat": min(float(s["min_lat"]) for s in way_segs),
                "max_lon": max(float(s["max_lon"]) for s in way_segs),
                "max_lat": max(float(s["max_lat"]) for s in way_segs),
                "active": 1,
            })
            existing_corridors[ext_id] = road_id

        for s in way_segs:
            segment_links.append((str(s["segment_id"]), road_id))

    for start in range(0, len(new_corridors), chunk_size):
        chunk = new_corridors[start : start + chunk_size]
        with mysql_db.engine.begin() as mconn:
            _bulk_insert_ignore(
                mconn,
                "road_corridors",
                _CORRIDOR_COLUMNS,
                chunk,
                geom_col="geometry",
                sub_batch=500,
            )

    for start in range(0, len(segment_links), 1000):
        batch = segment_links[start : start + 1000]
        params: Dict[str, object] = {}
        cases: List[str] = []
        in_keys: List[str] = []
        for idx, (seg_id, cid) in enumerate(batch):
            sk = f"s{idx}"
            ck = f"c{idx}"
            params[sk] = seg_id
            params[ck] = cid
            cases.append(f"WHEN :{sk} THEN :{ck}")
            in_keys.append(f":{sk}")
        sql = (
            f"UPDATE road_segments SET road_id = CASE segment_id {' '.join(cases)} END "
            f"WHERE segment_id IN ({', '.join(in_keys)})"
        )
        with mysql_db.engine.begin() as mconn:
            mconn.execute(text(sql), params)

    with mysql_db.session() as session:
        total_corridors = int(
            session.execute(text("SELECT COUNT(*) FROM road_corridors")).scalar() or 0
        )
        total_linked = int(
            session.execute(
                text("SELECT COUNT(*) FROM road_segments WHERE road_id IS NOT NULL")
            ).scalar()
            or 0
        )
        total_unlinked = int(
            session.execute(
                text("SELECT COUNT(*) FROM road_segments WHERE road_id IS NULL")
            ).scalar()
            or 0
        )

    return {
        "corridors_inserted": len(new_corridors),
        "segments_linked": len(segment_links),
        "mysql_total_corridors": total_corridors,
        "mysql_linked_segments": total_linked,
        "mysql_unlinked_segments": total_unlinked,
    }


def main(argv=None) -> int:
    import json

    parser = argparse.ArgumentParser(description="Load Pune PMC SQLite staging data into MySQL.")
    parser.add_argument("--sqlite", default=DEFAULT_SQLITE_PATH)
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    cfg = Config.from_env()
    db = Database(cfg.database_url)
    result = load_pune_pmc_sqlite_to_mysql(
        db,
        sqlite_path=args.sqlite,
        dry_run=not args.apply,
        chunk_size=args.chunk_size,
    )
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
