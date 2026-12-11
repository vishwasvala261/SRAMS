"""
Non-destructive, idempotent backfill utility linking existing `road_segments` rows
(e.g., pre-015 Pune pilot segments already in MySQL) to deterministic `road_corridors`
parent road rows without duplicating or modifying segment geometries.
"""

import logging
from typing import Dict, List, Optional
import uuid

from shapely import wkt as shapely_wkt
from shapely.geometry import MultiLineString
from sqlalchemy import func, inspect as sa_inspect, select

from ..models.gis import RoadCorridor, RoadSegment, generate_road_code

logger = logging.getLogger("srams.gis.corridor_backfill")


def inspect_corridor_backfill_plan(database) -> Dict[str, object]:
    """Read-only inspection reporting how many `road_segments` lack a parent `road_id`."""
    if not database.is_configured:
        raise RuntimeError("Database is not configured.")
    with database.session() as session:
        insp = sa_inspect(session.get_bind())
        has_corridors = insp.has_table("road_corridors")
        cols = (
            {str(c.get("name", "")).lower() for c in insp.get_columns("road_segments")}
            if insp.has_table("road_segments")
            else set()
        )
        has_road_id_col = "road_id" in cols
        total_segments = int(
            session.scalar(
                select(func.count()).select_from(RoadSegment).where(RoadSegment.active.is_(True))
            )
            or 0
        )
        if not has_corridors or not has_road_id_col:
            return {
                "schema_ready": False,
                "has_road_corridors_table": has_corridors,
                "has_road_id_column": has_road_id_col,
                "active_segments_total": total_segments,
                "segments_missing_road_id": total_segments,
                "existing_corridors": 0,
            }
        missing = int(
            session.scalar(
                select(func.count())
                .select_from(RoadSegment)
                .where(RoadSegment.active.is_(True), RoadSegment.road_id.is_(None))
            )
            or 0
        )
        existing_corridors = int(
            session.scalar(select(func.count()).select_from(RoadCorridor)) or 0
        )
        distinct_missing_ways = int(
            session.scalar(
                select(func.count(func.distinct(RoadSegment.primary_osm_way_id))).where(
                    RoadSegment.active.is_(True),
                    RoadSegment.road_id.is_(None),
                )
            )
            or 0
        )
        return {
            "schema_ready": True,
            "has_road_corridors_table": True,
            "has_road_id_column": True,
            "active_segments_total": total_segments,
            "segments_missing_road_id": missing,
            "distinct_osm_ways_to_link": distinct_missing_ways,
            "existing_corridors": existing_corridors,
        }


def backfill_road_corridors(
    database,
    *,
    dry_run: bool = True,
    batch_ways: int = 500,
) -> Dict[str, object]:
    """
    Create or reuse `RoadCorridor` records keyed by `(source_system='osm', external_road_id)`
    and link `RoadSegment.road_id` in bounded batches.
    """
    plan = inspect_corridor_backfill_plan(database)
    if dry_run or not plan.get("schema_ready") or int(plan.get("segments_missing_road_id", 0)) == 0:
        return {"dry_run": bool(dry_run), **plan, "corridors_created": 0, "segments_linked": 0}

    corridors_created = 0
    segments_linked = 0

    with database.session() as session:
        way_ids = [
            int(w)
            for w in session.execute(
                select(RoadSegment.primary_osm_way_id)
                .where(RoadSegment.active.is_(True), RoadSegment.road_id.is_(None))
                .distinct()
                .order_by(RoadSegment.primary_osm_way_id.asc())
            ).scalars()
            if w is not None and int(w) > 0
        ]

    for start in range(0, len(way_ids), max(50, int(batch_ways))):
        chunk_ways = way_ids[start : start + max(50, int(batch_ways))]
        with database.session() as session:
            with session.begin():
                segs = (
                    session.execute(
                        select(RoadSegment).where(
                            RoadSegment.active.is_(True),
                            RoadSegment.primary_osm_way_id.in_(chunk_ways),
                        )
                    )
                    .scalars()
                    .all()
                )
                by_way: Dict[int, List[RoadSegment]] = {}
                for seg in segs:
                    by_way.setdefault(int(seg.primary_osm_way_id), []).append(seg)

                ext_ids = [str(w) for w in by_way.keys()]
                existing_map: Dict[str, RoadCorridor] = {
                    str(c.external_road_id): c
                    for c in session.execute(
                        select(RoadCorridor).where(
                            RoadCorridor.source_system == "osm",
                            RoadCorridor.external_road_id.in_(ext_ids),
                        )
                    ).scalars()
                    if c.external_road_id is not None
                }

                for wid, way_segs in by_way.items():
                    ext_id = str(wid)
                    corridor = existing_map.get(ext_id)
                    if corridor is None:
                        rep = way_segs[0]
                        min_lon = min(float(s.min_lon) for s in way_segs)
                        min_lat = min(float(s.min_lat) for s in way_segs)
                        max_lon = max(float(s.max_lon) for s in way_segs)
                        max_lat = max(float(s.max_lat) for s in way_segs)
                        geom_wkt: Optional[str] = None
                        try:
                            lines = []
                            for s in way_segs:
                                g = shapely_wkt.loads(s.geometry)
                                if g.geom_type == "LineString":
                                    lines.append(g)
                            if len(lines) == 1:
                                geom_wkt = lines[0].wkt
                            elif len(lines) > 1:
                                geom_wkt = MultiLineString(lines).wkt
                        except Exception:
                            geom_wkt = rep.geometry

                        best_region = (
                            rep.municipality_region_id
                            or rep.subdistrict_region_id
                            or rep.district_region_id
                            or rep.state_region_id
                            or rep.country_region_id
                        )
                        cid = str(uuid.uuid4())
                        corridor = RoadCorridor(
                            road_id=cid,
                            road_code=generate_road_code(
                                source_system="osm",
                                external_road_id=ext_id,
                                road_id=cid,
                            ),
                            road_name=next((s.road_name for s in way_segs if s.road_name), None),
                            region_id=best_region,
                            country_region_id=rep.country_region_id,
                            state_region_id=rep.state_region_id,
                            district_region_id=rep.district_region_id,
                            subdistrict_region_id=rep.subdistrict_region_id,
                            municipality_region_id=rep.municipality_region_id,
                            source_system="osm",
                            external_road_id=ext_id,
                            road_type=rep.highway,
                            geometry=geom_wkt,
                            min_lon=min_lon,
                            min_lat=min_lat,
                            max_lon=max_lon,
                            max_lat=max_lat,
                            active=True,
                        )
                        session.add(corridor)
                        corridors_created += 1
                        existing_map[ext_id] = corridor

                    for s in way_segs:
                        if s.road_id is None:
                            s.road_id = corridor.road_id
                            segments_linked += 1

    post = inspect_corridor_backfill_plan(database)
    return {
        "dry_run": False,
        "corridors_created": corridors_created,
        "segments_linked": segments_linked,
        **post,
    }
