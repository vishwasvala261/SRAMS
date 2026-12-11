"""
Baseline preservation verification, State/UT road coverage audit, and India resource budgeting.
"""

import os
import shutil
from typing import Dict, List, Optional

from sqlalchemy import func, select, text

from ...config import default_gis_data_dir
from ...database import Database
from ...models.gis import (
    AdminRegion,
    CitizenReport,
    GisSourceMapping,
    RoadAssessment,
    RoadSegment,
    RoadSegmentSource,
    RoadWayMetadata,
)
from ...models.auth_roles import RoadMaintenanceAction


def capture_baseline(database: Database, *, data_dir: Optional[str] = None) -> Dict[str, object]:
    """Capture read-only integrity baseline of existing Pune and SRAMS GIS tables."""
    data_dir = data_dir or default_gis_data_dir()
    with database.session() as s:
        total_segments = int(s.scalar(select(func.count()).select_from(RoadSegment)) or 0)
        active_segments = int(
            s.scalar(
                select(func.count()).select_from(RoadSegment).where(RoadSegment.active.is_(True))
            )
            or 0
        )
        distinct_ways = int(
            s.scalar(select(func.count(func.distinct(RoadSegment.primary_osm_way_id)))) or 0
        )
        total_length_km = round(
            float(
                s.scalar(
                    select(func.coalesce(func.sum(RoadSegment.segment_length_m), 0.0)).where(
                        RoadSegment.active.is_(True)
                    )
                )
                or 0.0
            )
            / 1000.0,
            3,
        )
        pune_region = s.execute(
            select(AdminRegion.region_id, AdminRegion.name).where(
                AdminRegion.activation_status == "active",
                AdminRegion.region_type == "municipality",
            )
        ).first()
        pune_segments = 0
        pune_distinct_ways = 0
        if pune_region:
            pune_segments = int(
                s.scalar(
                    select(func.count())
                    .select_from(RoadSegment)
                    .where(
                        RoadSegment.active.is_(True),
                        RoadSegment.municipality_region_id == pune_region.region_id,
                    )
                )
                or 0
            )
            pune_distinct_ways = int(
                s.scalar(
                    select(func.count(func.distinct(RoadSegment.primary_osm_way_id))).where(
                        RoadSegment.municipality_region_id == pune_region.region_id
                    )
                )
                or 0
            )

        sources_count = int(s.scalar(select(func.count()).select_from(RoadSegmentSource)) or 0)
        metadata_count = int(s.scalar(select(func.count()).select_from(RoadWayMetadata)) or 0)
        admin_total = int(s.scalar(select(func.count()).select_from(AdminRegion)) or 0)
        admin_active = int(
            s.scalar(
                select(func.count())
                .select_from(AdminRegion)
                .where(AdminRegion.activation_status == "active")
            )
            or 0
        )
        assessments_count = int(s.scalar(select(func.count()).select_from(RoadAssessment)) or 0)
        reports_count = int(s.scalar(select(func.count()).select_from(CitizenReport)) or 0)
        maintenance_count = int(
            s.scalar(select(func.count()).select_from(RoadMaintenanceAction)) or 0
        )

        unassessed_count = int(
            s.scalar(
                select(func.count())
                .select_from(RoadSegment)
                .where(RoadSegment.active.is_(True), RoadSegment.condition == "grey")
            )
            or 0
        )

        spatial_indexes: List[str] = []
        dialect = s.get_bind().dialect.name
        if dialect == "mysql":
            for row in s.execute(
                text("SHOW INDEX FROM road_segments WHERE Index_type = 'SPATIAL'")
            ).all():
                spatial_indexes.append(str(row[2]))

    disk_target = data_dir if os.path.exists(data_dir) else os.getcwd()
    disk = shutil.disk_usage(disk_target)
    return {
        "total_segments": total_segments,
        "active_segments": active_segments,
        "distinct_osm_ways": distinct_ways,
        "total_length_km": total_length_km,
        "pune_municipality": pune_region.name if pune_region else None,
        "pune_active_segments": pune_segments,
        "pune_distinct_osm_ways": pune_distinct_ways,
        "road_segment_sources_count": sources_count,
        "road_way_metadata_count": metadata_count,
        "admin_regions_total": admin_total,
        "admin_regions_active": admin_active,
        "road_assessments_count": assessments_count,
        "citizen_reports_count": reports_count,
        "road_maintenance_actions_count": maintenance_count,
        "unassessed_segments": unassessed_count,
        "spatial_indexes": spatial_indexes,
        "disk_free_gb": round(disk.free / (1024**3), 2),
    }


def verify_preservation(before: Dict[str, object], after: Dict[str, object]) -> Dict[str, object]:
    """Compare post-promotion metrics against baseline ensuring zero Pune or history loss."""
    checks = {
        "pune_segments_preserved": int(after["pune_active_segments"]) >= int(before["pune_active_segments"]),
        "pune_osm_ways_preserved": int(after["pune_distinct_osm_ways"]) >= int(before["pune_distinct_osm_ways"]),
        "total_segments_non_decreasing": int(after["active_segments"]) >= int(before["active_segments"]),
        "assessments_preserved": int(after["road_assessments_count"]) >= int(before["road_assessments_count"]),
        "reports_preserved": int(after["citizen_reports_count"]) >= int(before["citizen_reports_count"]),
        "maintenance_preserved": int(after["road_maintenance_actions_count"]) >= int(before["road_maintenance_actions_count"]),
    }
    return {
        "all_passed": all(checks.values()),
        "checks": checks,
        "delta": {
            "new_active_segments": int(after["active_segments"]) - int(before["active_segments"]),
            "new_distinct_ways": int(after["distinct_osm_ways"]) - int(before["distinct_osm_ways"]),
            "new_sources": int(after["road_segment_sources_count"]) - int(before["road_segment_sources_count"]),
            "new_metadata": int(after["road_way_metadata_count"]) - int(before["road_way_metadata_count"]),
        },
    }


def national_coverage_report(database: Database) -> Dict[str, object]:
    """Report active segments, length km, and unassessed ratio grouped by Indian State/UT & highway class."""
    with database.session() as s:
        state_rows = s.execute(
            select(
                AdminRegion.region_id,
                AdminRegion.name,
                AdminRegion.region_type,
                AdminRegion.lgd_code,
                func.count(RoadSegment.segment_id),
                func.coalesce(func.sum(RoadSegment.segment_length_m), 0.0),
            )
            .outerjoin(
                RoadSegment,
                (RoadSegment.state_region_id == AdminRegion.region_id)
                & (RoadSegment.active.is_(True)),
            )
            .where(AdminRegion.region_type.in_(("state", "union_territory")))
            .group_by(
                AdminRegion.region_id,
                AdminRegion.name,
                AdminRegion.region_type,
                AdminRegion.lgd_code,
            )
            .order_by(AdminRegion.name.asc())
        ).all()

        highway_rows = s.execute(
            select(RoadSegment.highway, func.count(), func.coalesce(func.sum(RoadSegment.segment_length_m), 0.0))
            .where(RoadSegment.active.is_(True))
            .group_by(RoadSegment.highway)
            .order_by(func.count().desc())
        ).all()

        unassigned = int(
            s.scalar(
                select(func.count())
                .select_from(RoadSegment)
                .where(RoadSegment.active.is_(True), RoadSegment.state_region_id.is_(None))
            )
            or 0
        )

    return {
        "states_and_uts": [
            {
                "region_id": r[0],
                "name": r[1],
                "region_type": r[2],
                "lgd_code": r[3],
                "segment_count": int(r[4] or 0),
                "total_length_km": round(float(r[5] or 0.0) / 1000.0, 3),
            }
            for r in state_rows
        ],
        "states_with_roads": sum(1 for r in state_rows if int(r[4] or 0) > 0),
        "unassigned_state_segments": unassigned,
        "by_highway_class": [
            {
                "highway": r[0],
                "segment_count": int(r[1]),
                "total_length_km": round(float(r[2] or 0.0) / 1000.0, 3),
            }
            for r in highway_rows
        ],
    }
