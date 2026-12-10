"""
Two-level OSM deduplication and existing Pune identity preservation.

Level 1: Cross-cell `(osm_type, osm_id)` uniqueness when `clip=false` causes roads
crossing degree boundaries to appear in adjacent cells.
Level 2: Database identity reconciliation against `road_segments.primary_osm_way_id` and
`road_segment_sources.osm_way_id` so previously imported Pune ways are never duplicated.
"""

from dataclasses import dataclass
from typing import Dict, Iterable, Set, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models.gis import RoadSegment, RoadSegmentSource


@dataclass(frozen=True)
class ExistingDbWaySnapshot:
    known_way_ids: Set[int]
    segment_count_by_way: Dict[int, int]
    total_existing_segments: int


def load_existing_way_ids(session: Session) -> ExistingDbWaySnapshot:
    """
    Fetch distinct OSM way IDs already stored in `road_segments` and `road_segment_sources`.
    Uses set membership in memory (~53k ints for Pune < 5 MB; scales cleanly to millions).
    """
    known: Set[int] = set()
    counts: Dict[int, int] = {}
    total_segs = 0

    for wid in session.execute(select(RoadSegment.primary_osm_way_id)).scalars():
        w_int = int(wid)
        known.add(w_int)
        counts[w_int] = counts.get(w_int, 0) + 1
        total_segs += 1

    for wid in session.execute(select(RoadSegmentSource.osm_way_id)).scalars():
        known.add(int(wid))

    return ExistingDbWaySnapshot(
        known_way_ids=known,
        segment_count_by_way=counts,
        total_existing_segments=total_segs,
    )


def load_existing_way_ids_for_subset(
    session: Session, candidate_way_ids: Iterable[int]
) -> Set[int]:
    """Bounded chunked lookup checking which `candidate_way_ids` already exist in DB."""
    ids = sorted({int(w) for w in candidate_way_ids if w is not None})
    if not ids:
        return set()
    found: Set[int] = set()
    chunk_size = 1000
    for i in range(0, len(ids), chunk_size):
        chunk = ids[i : i + chunk_size]
        for wid in session.execute(
            select(RoadSegment.primary_osm_way_id).where(RoadSegment.primary_osm_way_id.in_(chunk))
        ).scalars():
            found.add(int(wid))
        for wid in session.execute(
            select(RoadSegmentSource.osm_way_id).where(RoadSegmentSource.osm_way_id.in_(chunk))
        ).scalars():
            found.add(int(wid))
    return found


class WayDeduplicator:
    """Tracks seen `(osm_type, osm_id)` keys inside an extraction/promotion pass."""

    def __init__(self, initial_keys: Iterable[Tuple[str, int]] = ()):
        self._seen: Set[Tuple[str, int]] = {(str(t).lower(), int(i)) for t, i in initial_keys}

    def mark_if_new(self, osm_type: str, osm_id: int) -> bool:
        key = (str(osm_type or "way").lower(), int(osm_id))
        if key in self._seen:
            return False
        self._seen.add(key)
        return True

    def __len__(self) -> int:
        return len(self._seen)
