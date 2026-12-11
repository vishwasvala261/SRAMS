"""
Safe, idempotent metadata enrichment backfill and rollback utility for existing imported roads.

Reads cached OSM partition files on disk, cross-matches existing `road_segments.primary_osm_way_id`
values in `srams_db`, and populates the additive `road_way_metadata` table without altering any
existing `road_segments` UUIDs, geometries, conditions, `road_segment_sources` rows, or external
D:\\ tablespaces.
"""

import glob
import json
import os
import shutil
from collections import Counter
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from sqlalchemy import func, inspect as sa_inspect, select, text

from ..config import BACKEND_DIR, default_gis_backup_dir, default_gis_partitions_dir
from ..database import Database
from ..models.gis import AdminRegion, RoadSegment, RoadSegmentSource, RoadWayMetadata
from .migrate import _split_sql_statements
from .search_normalizer import SEARCHABLE_TAG_KEYS, build_way_metadata_fields

MIGRATION_004_PATH = os.path.join(BACKEND_DIR, "migrations", "004_road_search_metadata.sql")


def discover_partition_files(
    partitions_dir: str,
    explicit_files: Optional[Sequence[str]] = None,
) -> List[str]:
    if explicit_files:
        return [os.path.abspath(p) for p in explicit_files if os.path.isfile(p)]
    if not os.path.isdir(partitions_dir):
        return []
    return sorted(glob.glob(os.path.join(partitions_dir, "*.jsonl")))


def _select_candidate_partitions_by_db_bbox(
    session, all_partition_paths: Sequence[str]
) -> List[str]:
    """Narrow partition files to 1x1 degree tiles intersecting existing active segments when filenames carry lat/lon."""
    bbox_row = session.execute(
        select(
            func.min(RoadSegment.min_lon),
            func.max(RoadSegment.max_lon),
            func.min(RoadSegment.min_lat),
            func.max(RoadSegment.max_lat),
        ).where(RoadSegment.active.is_(True))
    ).one()
    min_lon, max_lon, min_lat, max_lat = bbox_row
    if min_lon is None or max_lon is None or min_lat is None or max_lat is None:
        return list(all_partition_paths)

    lat_min_tile = int(min_lat // 1)
    lat_max_tile = int(max_lat // 1)
    lon_min_tile = int(min_lon // 1)
    lon_max_tile = int(max_lon // 1)
    wanted_suffixes = {
        f"lat{la}_lon{lo}.jsonl"
        for la in range(lat_min_tile, lat_max_tile + 1)
        for lo in range(lon_min_tile, lon_max_tile + 1)
    }

    matched = [
        p
        for p in all_partition_paths
        if any(p.endswith(f"__{suf}") or os.path.basename(p) == suf for suf in wanted_suffixes)
    ]
    return matched or list(all_partition_paths)


def _scan_matching_way_metadata(
    way_ids_in_db: set,
    partition_paths: Sequence[str],
) -> Tuple[Dict[int, Dict[str, object]], Dict[str, int]]:
    enriched: Dict[int, Dict[str, object]] = {}
    matched_ways_total = 0
    seen_matched_ids = set()
    tag_counts: Counter = Counter()

    for ppath in partition_paths:
        if not os.path.isfile(ppath):
            continue
        with open(ppath, "r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                row = json.loads(line)
                wid = int(row.get("id", 0))
                if wid not in way_ids_in_db:
                    continue
                if wid not in seen_matched_ids:
                    seen_matched_ids.add(wid)
                    matched_ways_total += 1
                tags = row.get("t") or {}
                fields = build_way_metadata_fields(tags)
                if fields is None:
                    continue
                if wid not in enriched:
                    for key in SEARCHABLE_TAG_KEYS:
                        if str(tags.get(key, "")).strip():
                            tag_counts[key] += 1
                enriched[wid] = fields

    stats = {
        "matched_ways_in_partitions": matched_ways_total,
        "enriched_ways_count": len(enriched),
        "tag_counts": dict(tag_counts),
    }
    return enriched, stats


def inspect_metadata_backfill_plan(
    database: Database,
    partitions_dir: Optional[str] = None,
    partition_files: Optional[Sequence[str]] = None,
) -> Dict[str, object]:
    """
    Execute a strictly read-only dry-run audit against the configured database and partition files.
    Never modifies any schema or data.
    """
    if not database.is_configured or database.engine is None:
        raise RuntimeError("Database is not configured.")

    partitions_dir = partitions_dir or default_gis_partitions_dir()
    all_paths = discover_partition_files(partitions_dir, explicit_files=partition_files)
    with database.session() as session:
        dialect = session.get_bind().dialect.name
        has_meta_table = sa_inspect(session.get_bind()).has_table("road_way_metadata")

        candidate_paths = (
            all_paths
            if partition_files
            else _select_candidate_partitions_by_db_bbox(session, all_paths)
        )

        admin_count = int(session.scalar(select(func.count()).select_from(AdminRegion)) or 0)
        seg_count = int(session.scalar(select(func.count()).select_from(RoadSegment)) or 0)
        src_count = int(session.scalar(select(func.count()).select_from(RoadSegmentSource)) or 0)
        existing_meta_count = (
            int(session.scalar(select(func.count()).select_from(RoadWayMetadata)) or 0)
            if has_meta_table
            else 0
        )

        seg_count_by_way = {
            int(wid): int(cnt)
            for wid, cnt in session.execute(
                select(RoadSegment.primary_osm_way_id, func.count()).group_by(
                    RoadSegment.primary_osm_way_id
                )
            ).all()
        }

    way_ids_in_db = set(seg_count_by_way.keys())
    enriched_map, scan_stats = _scan_matching_way_metadata(way_ids_in_db, candidate_paths)

    segments_covered = sum(seg_count_by_way.get(wid, 0) for wid in enriched_map)
    total_payload_bytes = sum(
        sum(len(str(v or "").encode("utf-8")) for v in fields.values()) + 64
        for fields in enriched_map.values()
    )
    est_data_mb = round(total_payload_bytes / (1024 * 1024), 3)
    # Include secondary B-tree + MySQL InnoDB FULLTEXT index multiplier (~2.8x) + 35% buffer
    est_mysql_total_mb = round(est_data_mb * 2.8 * 1.35, 3)

    sample_checks = {}
    sample_terms = [
        ("NH 48", ("nh 48", "nh48")),
        ("SH 60", ("sh 60", "sh60")),
        ("FC Road", ("fc road", "ferguson college", "fergusson college")),
        ("JM Road", ("jm road", "jangli maharaj")),
        ("MG Road", ("mg road", "mahatma gandhi")),
        ("Karve Road", ("karve road", "karve")),
        ("Sinhagad Road", ("sinhagad road", "sinhagad")),
        ("Tilak Road", ("tilak road", "lokmanya tilak")),
        ("Baner Road", ("baner road", "baner")),
        ("University Road", ("university road",)),
    ]
    for label, terms in sample_terms:
        hits = []
        hit_way_total = 0
        hit_seg_total = 0
        for wid, fields in enriched_map.items():
            stext = str(fields.get("search_text") or "").lower()
            if any(t in stext for t in terms):
                hit_way_total += 1
                hit_seg_total += seg_count_by_way.get(wid, 0)
                if len(hits) < 3:
                    hits.append(
                        {
                            "osm_way_id": wid,
                            "name": fields.get("name"),
                            "alt_name": fields.get("alt_name"),
                            "name_mr": fields.get("name_mr"),
                            "raw_ref": fields.get("raw_ref"),
                            "ref_old": fields.get("ref_old"),
                            "normalized_refs": fields.get("normalized_refs"),
                        }
                    )
        sample_checks[label] = {
            "matching_ways": hit_way_total,
            "matching_segments": hit_seg_total,
            "samples": hits,
        }

    disk_free = {}
    for drv in ("C:\\", "D:\\"):
        if os.path.exists(drv):
            disk_free[drv] = round(shutil.disk_usage(drv).free / (1024**3), 2)

    return {
        "mode": "dry_run",
        "dialect": dialect,
        "partitions_scanned": [os.path.basename(p) for p in candidate_paths],
        "table_exists_road_way_metadata": has_meta_table,
        "existing_counts": {
            "admin_regions": admin_count,
            "road_segments": seg_count,
            "road_segment_sources": src_count,
            "road_way_metadata": existing_meta_count,
        },
        "affected_counts": {
            "existing_road_segments_modified": 0,
            "existing_road_segment_sources_modified": 0,
            "existing_admin_regions_modified": 0,
            "distinct_ways_in_db": len(way_ids_in_db),
            "matched_ways_in_partitions": scan_stats["matched_ways_in_partitions"],
            "unmatched_ways_in_partitions": len(way_ids_in_db) - scan_stats["matched_ways_in_partitions"],
            "road_way_metadata_rows_to_upsert": scan_stats["enriched_ways_count"],
            "segments_receiving_search_metadata": segments_covered,
        },
        "osm_tag_coverage": scan_stats["tag_counts"],
        "estimated_storage": {
            "raw_payload_mb": est_data_mb,
            "projected_mysql_table_plus_indexes_mb": est_mysql_total_mb,
            "external_tablespaces_modified": False,
        },
        "free_disk_gib": disk_free,
        "sample_search_preview": sample_checks,
        "rollback_sql": "DROP TABLE IF EXISTS `road_way_metadata`;",
    }


def apply_metadata_backfill(
    database: Database,
    partitions_dir: Optional[str] = None,
    partition_files: Optional[Sequence[str]] = None,
    backup_dir: Optional[str] = None,
    batch_size: int = 1000,
) -> Dict[str, object]:
    """
    Create `road_way_metadata` via idempotent migration 004, snapshot pre-change verification metadata,
    and upsert enriched OSM way metadata without modifying `road_segments` or `road_segment_sources`.
    """
    if not database.is_configured or database.engine is None:
        raise RuntimeError("Database is not configured.")

    partitions_dir = partitions_dir or default_gis_partitions_dir()
    backup_dir = backup_dir or default_gis_backup_dir()
    dry = inspect_metadata_backfill_plan(
        database=database, partitions_dir=partitions_dir, partition_files=partition_files
    )

    os.makedirs(backup_dir, exist_ok=True)
    if not os.access(backup_dir, os.W_OK):
        raise PermissionError(f"Backup directory is not writable: {backup_dir}")

    # Snapshot any existing road_way_metadata rows if re-running before modifying DB
    pre_existing_rows = []
    if dry["table_exists_road_way_metadata"]:
        with database.session() as session:
            for row in session.execute(select(RoadWayMetadata)).scalars():
                pre_existing_rows.append(
                    {
                        "osm_way_id": int(row.osm_way_id),
                        "name": row.name,
                        "raw_ref": row.raw_ref,
                        "normalized_refs": row.normalized_refs,
                    }
                )

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = os.path.join(backup_dir, f"road_metadata_pre_004_{ts}.json")
    snapshot_payload = {
        "created_at_utc": ts,
        "backup_dir_writable": True,
        "pre_change_summary": {
            "dialect": dry["dialect"],
            "existing_counts": dry["existing_counts"],
            "affected_counts": dry["affected_counts"],
            "rollback_sql": dry["rollback_sql"],
            "pre_existing_metadata_rows": pre_existing_rows,
        },
    }
    with open(backup_path, "w", encoding="utf-8") as bfh:
        json.dump(snapshot_payload, bfh, indent=2, ensure_ascii=False)

    # Read back and verify backup file integrity BEFORE any database DDL/DML executes
    if not os.path.isfile(backup_path) or os.path.getsize(backup_path) == 0:
        raise RuntimeError(f"Backup snapshot verification failed (empty or missing): {backup_path}")
    with open(backup_path, "r", encoding="utf-8") as verify_fh:
        verified_snapshot = json.load(verify_fh)
    if verified_snapshot.get("created_at_utc") != ts:
        raise RuntimeError(f"Backup snapshot read-back timestamp mismatch: {backup_path}")

    # Apply idempotent schema DDL
    with database.engine.begin() as conn:
        if conn.dialect.name == "mysql":
            with open(MIGRATION_004_PATH, "r", encoding="utf-8") as sfh:
                sql_004 = sfh.read()
            for stmt in _split_sql_statements(sql_004):
                conn.execute(text(stmt))
        else:
            RoadWayMetadata.__table__.create(bind=conn, checkfirst=True)

    # Scan partitions once more cleanly to upsert rows in bounded chunks
    all_paths = discover_partition_files(partitions_dir, explicit_files=partition_files)
    with database.session() as session:
        candidate_paths = (
            all_paths
            if partition_files
            else _select_candidate_partitions_by_db_bbox(session, all_paths)
        )
        way_ids_in_db = set(
            int(wid)
            for wid in session.execute(
                select(RoadSegment.primary_osm_way_id).distinct()
            ).scalars()
        )

    enriched_map, _ = _scan_matching_way_metadata(way_ids_in_db, candidate_paths)
    items = sorted(enriched_map.items(), key=lambda kv: kv[0])
    inserted = 0
    updated = 0

    for idx in range(0, len(items), batch_size):
        chunk = items[idx : idx + batch_size]
        chunk_ids = [wid for wid, _ in chunk]
        with database.session() as session:
            with session.begin():
                existing = {
                    int(m.osm_way_id): m
                    for m in session.execute(
                        select(RoadWayMetadata).where(RoadWayMetadata.osm_way_id.in_(chunk_ids))
                    ).scalars()
                }
                to_add: List[RoadWayMetadata] = []
                for wid, fields in chunk:
                    row = existing.get(wid)
                    if row is not None:
                        for col, val in fields.items():
                            setattr(row, col, val)
                        updated += 1
                    else:
                        to_add.append(RoadWayMetadata(osm_way_id=wid, **fields))
                        inserted += 1
                if to_add:
                    session.add_all(to_add)

    with database.session() as session:
        post_counts = {
            "admin_regions": int(session.scalar(select(func.count()).select_from(AdminRegion)) or 0),
            "road_segments": int(session.scalar(select(func.count()).select_from(RoadSegment)) or 0),
            "road_segment_sources": int(
                session.scalar(select(func.count()).select_from(RoadSegmentSource)) or 0
            ),
            "road_way_metadata": int(
                session.scalar(select(func.count()).select_from(RoadWayMetadata)) or 0
            ),
        }
        segments_covered_after = int(
            session.scalar(
                select(func.count(func.distinct(RoadSegment.segment_id)))
                .select_from(RoadSegment)
                .join(
                    RoadWayMetadata,
                    RoadSegment.primary_osm_way_id == RoadWayMetadata.osm_way_id,
                )
                .where(RoadSegment.active.is_(True))
            )
            or 0
        )

    expected_ways = int(dry["affected_counts"]["road_way_metadata_rows_to_upsert"])
    expected_segs = int(dry["affected_counts"]["segments_receiving_search_metadata"])
    counts_verified = (
        post_counts["road_way_metadata"] >= expected_ways
        and segments_covered_after >= expected_segs
    )
    if not counts_verified:
        raise RuntimeError(
            f"Post-backfill verification failed: metadata_rows={post_counts['road_way_metadata']} "
            f"(expected {expected_ways}), covered_segments={segments_covered_after} (expected {expected_segs})"
        )

    return {
        "mode": "applied",
        "backup_snapshot_path": backup_path,
        "backup_verified": True,
        "inserted": inserted,
        "updated": updated,
        "expected_counts": {
            "road_way_metadata": expected_ways,
            "segments_receiving_search_metadata": expected_segs,
        },
        "verified_counts": {
            **post_counts,
            "segments_receiving_search_metadata": segments_covered_after,
        },
        "counts_verified": counts_verified,
        "pre_counts": dry["existing_counts"],
        "post_counts": post_counts,
        "existing_records_preserved": (
            post_counts["admin_regions"] == dry["existing_counts"]["admin_regions"]
            and post_counts["road_segments"] == dry["existing_counts"]["road_segments"]
            and post_counts["road_segment_sources"] == dry["existing_counts"]["road_segment_sources"]
        ),
    }


def rollback_metadata_backfill(database: Database, *, confirm_drop: bool = False) -> Dict[str, object]:
    """
    Drop the additive `road_way_metadata` table ONLY when `confirm_drop=True`.
    Never modifies or deletes existing `road_segments`, `road_segment_sources`, `admin_regions`,
    or their external InnoDB tablespaces.
    """
    if not confirm_drop:
        raise ValueError(
            "Rollback drops the entire `road_way_metadata` table. Pass confirm_drop=True (--confirm-drop) explicitly."
        )
    if not database.is_configured or database.engine is None:
        raise RuntimeError("Database is not configured.")

    with database.engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS road_way_metadata"))

    with database.session() as session:
        still_has = sa_inspect(session.get_bind()).has_table("road_way_metadata")
        counts = {
            "admin_regions": int(session.scalar(select(func.count()).select_from(AdminRegion)) or 0),
            "road_segments": int(session.scalar(select(func.count()).select_from(RoadSegment)) or 0),
            "road_segment_sources": int(
                session.scalar(select(func.count()).select_from(RoadSegmentSource)) or 0
            ),
        }

    return {
        "mode": "rolled_back",
        "sql_executed": "DROP TABLE IF EXISTS road_way_metadata",
        "road_way_metadata_exists": still_has,
        "preserved_counts": counts,
    }
