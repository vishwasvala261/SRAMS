"""
Safe, dry-runnable promoter moving validated staged OSM ways into SRAMS GIS tables.

Guarantees:
- Never inserts duplicate copies for existing `primary_osm_way_id` / `road_segment_sources.osm_way_id`.
- Preserves existing Pune road UUIDs, geometries, conditions, assessments, reports, and maintenance history.
- Assigns hierarchical `admin_regions` (`country`, `state`/`UT`, `district`, `subdistrict`, `municipality`)
  via STRtree spatial join without marking unactivated regions as active SRAMS intelligence.
- Sets all newly promoted roads to explicit unassessed (`grey` / `unverified` / `unassessed`) state.
"""

from datetime import datetime, timezone
import json
import uuid
from typing import Dict, List, Optional, Tuple

from shapely import STRtree, prepare as shapely_prepare, wkt as shapely_wkt
from shapely.geometry import Point
from sqlalchemy import func, inspect as sa_inspect, select

from ...database import Database
from ...models.gis import (
    AdminRegion,
    GisImportBatch,
    GisSourceMapping,
    RoadSegment,
    RoadSegmentSource,
    RoadWayMetadata,
)
from ..constants import (
    ASSESSMENT_UNVERIFIED,
    CONDITION_GREY,
    PRIORITY_UNASSESSED,
)
from ..search_normalizer import build_way_metadata_fields
from ..segmentation import SegmentedRoadRecord
from .deduplicator import load_existing_way_ids_for_subset
from .geometry import decode_feature_geometry, segment_normalized_way
from .normalizer import normalize_osm_feature
from .staging import StagingStore


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _load_admin_index(database: Database):
    with database.session() as s:
        rows = s.execute(
            select(
                AdminRegion.region_id,
                AdminRegion.region_type,
                AdminRegion.geometry,
            )
        ).all()
    geoms = []
    meta = []
    for rid, rtype, geom_wkt in rows:
        try:
            g = shapely_wkt.loads(geom_wkt)
            shapely_prepare(g)
            geoms.append(g)
            meta.append({"region_id": str(rid), "region_type": str(rtype)})
        except Exception:
            continue
    return (STRtree(geoms) if geoms else None), meta


def _resolve_regions(
    rec: SegmentedRoadRecord,
    tree: Optional[STRtree],
    meta: List[Dict[str, str]],
) -> Dict[str, Optional[str]]:
    out = {
        "country_region_id": None,
        "state_region_id": None,
        "district_region_id": None,
        "subdistrict_region_id": None,
        "municipality_region_id": None,
    }
    if tree is None:
        return out
    mid_lon = (rec.min_lon + rec.max_lon) * 0.5
    mid_lat = (rec.min_lat + rec.max_lat) * 0.5
    try:
        idxs = tree.query(Point(mid_lon, mid_lat), predicate="intersects")
    except Exception:
        return out
    for idx in idxs:
        m = meta[int(idx)]
        rtype = m["region_type"]
        if rtype == "country":
            out["country_region_id"] = m["region_id"]
        elif rtype in {"state", "union_territory"}:
            out["state_region_id"] = m["region_id"]
        elif rtype == "district":
            out["district_region_id"] = m["region_id"]
        elif rtype == "subdistrict":
            out["subdistrict_region_id"] = m["region_id"]
        elif rtype == "municipality":
            out["municipality_region_id"] = m["region_id"]
    return out


class StagingPromoter:
    """Evaluates dry-run promotion stats and safely promotes staged OSM ways into target DB."""

    def __init__(
        self,
        *,
        staging: StagingStore,
        target_db: Database,
        max_segment_length_m: float = 100.0,
        chunk_size: int = 500,
        preserve_existing_ways: bool = True,
        update_existing_metadata: bool = False,
    ):
        self.staging = staging
        self.target_db = target_db
        self.max_segment_length_m = float(max_segment_length_m)
        self.chunk_size = max(50, int(chunk_size))
        self.preserve_existing_ways = bool(preserve_existing_ways)
        self.update_existing_metadata = bool(update_existing_metadata)

    def dry_run_summary(self, batch_key: str) -> Dict[str, object]:
        """
        Read-only analysis comparing staged valid ways against `self.target_db`.
        Computes exact inserts vs. preserved existing ways (Pune protection) without modifying DB.
        """
        val = self.staging.validation_summary(batch_key)
        expected_new_ways = 0
        expected_new_segments = 0
        preserved_existing_ways = 0
        ways_to_update_metadata = 0
        decode_failures = 0

        for chunk in self.staging.iter_valid_unpromoted_ways(
            batch_key, include_already_promoted=True, chunk_size=self.chunk_size
        ):
            with self.target_db.session() as ts:
                existing_ids = load_existing_way_ids_for_subset(
                    ts, [int(r.osm_id) for r in chunk]
                )
            for row in chunk:
                oid = int(row.osm_id)
                if oid in existing_ids:
                    if self.preserve_existing_ways:
                        preserved_existing_ways += 1
                    if self.update_existing_metadata:
                        ways_to_update_metadata += 1
                    continue
                geom, gerr = decode_feature_geometry(row.wkt_geometry)
                if gerr or geom is None:
                    decode_failures += 1
                    continue
                tags = json.loads(row.raw_tags_json)
                norm, nerr = normalize_osm_feature(
                    osm_type=row.osm_type,
                    osm_id=oid,
                    raw_tags=tags,
                    edit_timestamp=row.edit_timestamp,
                    osm_version=row.osm_version,
                    minor_version=row.minor_version,
                )
                if nerr or norm is None:
                    decode_failures += 1
                    continue
                segs = segment_normalized_way(
                    norm, geom, max_segment_length_m=self.max_segment_length_m
                )
                if not segs:
                    decode_failures += 1
                    continue
                expected_new_ways += 1
                expected_new_segments += len(segs)

        # Conservative estimate from observed Pune MySQL sizing (~3.28 KB/segment data+indexes across segments+sources)
        est_new_storage_mb = round((expected_new_segments * 3.28) / 1024.0, 2)
        return {
            "batch_key": batch_key,
            "mode": "dry_run",
            "preserve_existing_ways": self.preserve_existing_ways,
            "update_existing_metadata": self.update_existing_metadata,
            "staging_validation": val,
            "expected_new_ways": expected_new_ways,
            "expected_new_segments": expected_new_segments,
            "preserved_existing_ways_skipped": preserved_existing_ways,
            "existing_ways_metadata_updates": ways_to_update_metadata,
            "decode_or_segmentation_skips": decode_failures,
            "estimated_new_storage_mb": est_new_storage_mb,
        }

    def promote(
        self,
        batch_key: str,
        *,
        snapshot_timestamp: str = "",
        source_name: str = "ohsome_v2_geoparquet",
    ) -> Dict[str, object]:
        """Promote validated, unpromoted staged ways into `self.target_db` safely."""
        batch_id = str(uuid.uuid4())
        with self.target_db.session() as ts:
            with ts.begin():
                ts.add(
                    GisImportBatch(
                        import_batch_id=batch_id,
                        source=source_name[:64],
                        source_version=snapshot_timestamp[:128] or None,
                        partition_key=f"osm_ingestion:{batch_key}",
                        processing_status="running",
                    )
                )

        tree, meta = _load_admin_index(self.target_db)
        inserted_ways = 0
        inserted_segments = 0
        preserved_skipped_ways = 0
        updated_metadata_ways = 0
        skipped_invalid = 0

        for chunk in self.staging.iter_valid_unpromoted_ways(
            batch_key, include_already_promoted=False, chunk_size=self.chunk_size
        ):
            with self.target_db.session() as ts:
                existing_ids = load_existing_way_ids_for_subset(
                    ts, [int(r.osm_id) for r in chunk]
                )

            pending_segs: List[SegmentedRoadRecord] = []
            metadata_updates: Dict[int, Dict[str, object]] = {}
            way_provenance: Dict[int, Dict[str, object]] = {}
            handled_oids: List[int] = []

            for row in chunk:
                oid = int(row.osm_id)
                tags = json.loads(row.raw_tags_json)
                if oid in existing_ids:
                    if self.preserve_existing_ways:
                        preserved_skipped_ways += 1
                    if self.update_existing_metadata:
                        fields = build_way_metadata_fields(tags)
                        if fields:
                            metadata_updates[oid] = fields
                            updated_metadata_ways += 1
                    handled_oids.append(oid)
                    continue

                geom, gerr = decode_feature_geometry(row.wkt_geometry)
                if gerr or geom is None:
                    skipped_invalid += 1
                    continue
                norm, nerr = normalize_osm_feature(
                    osm_type=row.osm_type,
                    osm_id=oid,
                    raw_tags=tags,
                    edit_timestamp=row.edit_timestamp,
                    osm_version=row.osm_version,
                    minor_version=row.minor_version,
                )
                if nerr or norm is None:
                    skipped_invalid += 1
                    continue
                segs = segment_normalized_way(
                    norm, geom, max_segment_length_m=self.max_segment_length_m
                )
                if not segs:
                    skipped_invalid += 1
                    continue

                inserted_ways += 1
                pending_segs.extend(segs)
                if norm.search_metadata:
                    metadata_updates[oid] = norm.search_metadata
                way_provenance[oid] = {
                    "osm_type": norm.osm_type,
                    "edit_timestamp": norm.edit_timestamp,
                    "osm_version": norm.osm_version,
                    "source_cell_id": row.source_cell_id,
                }
                handled_oids.append(oid)

            # Flush bounded DB transaction for this chunk
            with self.target_db.session() as ts:
                with ts.begin():
                    if pending_segs:
                        seg_keys = [s.segment_key for s in pending_segs]
                        existing_key_set = set(
                            ts.execute(
                                select(RoadSegment.segment_key).where(
                                    RoadSegment.segment_key.in_(seg_keys)
                                )
                            ).scalars()
                        )
                        new_segs: List[RoadSegment] = []
                        new_sources: List[RoadSegmentSource] = []
                        first_seg_for_way: Dict[int, str] = {}
                        for rec in pending_segs:
                            if rec.segment_key in existing_key_set:
                                continue
                            seg_id = str(uuid.uuid4())
                            regs = _resolve_regions(rec, tree, meta)
                            new_segs.append(
                                RoadSegment(
                                    segment_id=seg_id,
                                    segment_key=rec.segment_key,
                                    road_name=rec.road_name,
                                    road_ref=rec.road_ref,
                                    osm_way_ids=rec.osm_way_ids_json,
                                    primary_osm_way_id=rec.primary_osm_way_id,
                                    highway=rec.highway,
                                    network_layer=rec.network_layer,
                                    surface=rec.surface,
                                    smoothness=rec.smoothness,
                                    width_m=rec.width_m,
                                    lanes=rec.lanes,
                                    maxspeed=rec.maxspeed,
                                    oneway=rec.oneway,
                                    access=rec.access,
                                    bridge=rec.bridge,
                                    tunnel=rec.tunnel,
                                    layer=rec.layer,
                                    service_type=rec.service_type,
                                    geometry=rec.wkt_geometry,
                                    min_lon=rec.min_lon,
                                    min_lat=rec.min_lat,
                                    max_lon=rec.max_lon,
                                    max_lat=rec.max_lat,
                                    segment_length_m=rec.segment_length_m,
                                    country_code="IN",
                                    country_region_id=regs["country_region_id"],
                                    state_region_id=regs["state_region_id"],
                                    district_region_id=regs["district_region_id"],
                                    subdistrict_region_id=regs["subdistrict_region_id"],
                                    municipality_region_id=regs["municipality_region_id"],
                                    condition=CONDITION_GREY,
                                    assessment_status=ASSESSMENT_UNVERIFIED,
                                    maintenance_priority=PRIORITY_UNASSESSED,
                                    import_batch_id=batch_id,
                                    active=True,
                                )
                            )
                            new_sources.append(
                                RoadSegmentSource(
                                    segment_id=seg_id,
                                    source_type="osm_way",
                                    osm_way_id=rec.primary_osm_way_id,
                                    start_node_id=None,
                                    end_node_id=None,
                                    node_ids_json=rec.node_ids_json,
                                    raw_tags_json=rec.raw_tags_json,
                                    import_batch_id=batch_id,
                                )
                            )
                            first_seg_for_way.setdefault(rec.primary_osm_way_id, seg_id)
                        if new_segs:
                            ts.add_all(new_segs)
                            ts.flush()
                            ts.add_all(new_sources)
                            inserted_segments += len(new_segs)

                        for oid, seg_id in first_seg_for_way.items():
                            ext_id = f"way:{oid}"
                            existing_map = ts.execute(
                                select(GisSourceMapping).where(
                                    GisSourceMapping.entity_type == "road_way",
                                    GisSourceMapping.source_system == source_name[:32],
                                    GisSourceMapping.external_id == ext_id,
                                )
                            ).scalar_one_or_none()
                            if existing_map is None:
                                ts.add(
                                    GisSourceMapping(
                                        entity_type="road_way",
                                        srams_id=seg_id,
                                        source_system=source_name[:32],
                                        external_id=ext_id,
                                        verification_status="imported",
                                        metadata_json=json.dumps(way_provenance.get(oid, {})),
                                    )
                                )

                    if metadata_updates and sa_inspect(ts.get_bind()).has_table("road_way_metadata"):
                        existing_meta = {
                            int(m.osm_way_id): m
                            for m in ts.execute(
                                select(RoadWayMetadata).where(
                                    RoadWayMetadata.osm_way_id.in_(list(metadata_updates.keys()))
                                )
                            ).scalars()
                        }
                        new_meta: List[RoadWayMetadata] = []
                        for wid, fields in metadata_updates.items():
                            row_m = existing_meta.get(wid)
                            if row_m is not None:
                                for col, val in fields.items():
                                    setattr(row_m, col, val)
                            else:
                                new_meta.append(RoadWayMetadata(osm_way_id=wid, **fields))
                        if new_meta:
                            ts.add_all(new_meta)

            self.staging.mark_promoted(batch_key, handled_oids)

        with self.target_db.session() as ts:
            with ts.begin():
                b = ts.get(GisImportBatch, batch_id)
                if b:
                    b.processing_status = "completed"
                    b.total_objects = inserted_ways + preserved_skipped_ways
                    b.inserted_count = inserted_segments
                    b.updated_count = updated_metadata_ways
                    b.error_count = skipped_invalid
                    b.completion_time = _utc_now()

        return {
            "import_batch_id": batch_id,
            "batch_key": batch_key,
            "status": "completed",
            "inserted_ways": inserted_ways,
            "inserted_segments": inserted_segments,
            "preserved_existing_ways_skipped": preserved_skipped_ways,
            "updated_metadata_ways": updated_metadata_ways,
            "skipped_invalid": skipped_invalid,
        }
