"""
Isolated staging database ORM and repository for hosted OSM GeoParquet ingestion.

Supports both a standalone staging SQLite database (keeping production MySQL untouched
during extraction/validation/dry-run) and additive production MySQL staging tables
mirroring `backend/migrations/008_osm_ingestion_staging.sql`.
"""

from datetime import datetime, timezone
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

from sqlalchemy import BigInteger, DateTime, Double, ForeignKeyConstraint, Index, Integer, String, Text, create_engine, func, select
from sqlalchemy.dialects.mysql import LONGTEXT as MySQLLONGTEXT
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from .grid import GridCell
from .normalizer import NormalizedOsmWay


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class StagingBase(DeclarativeBase):
    pass


class StagedIngestionBatch(StagingBase):
    __tablename__ = "osm_ingestion_batches"
    __table_args__ = {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"}

    batch_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    import_batch_id: Mapped[str] = mapped_column(String(36), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="ohsome_v2")
    snapshot_timestamp: Mapped[str] = mapped_column(String(64), nullable=False)
    highway_filter: Mapped[str] = mapped_column(Text, nullable=False)
    grid_step_deg: Mapped[float] = mapped_column(Double, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="initialized")
    total_cells: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_cells: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    empty_cells: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_cells: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    subdivided_cells: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, onupdate=_utc_now
    )


class StagedIngestionCell(StagingBase):
    __tablename__ = "osm_ingestion_cells"
    __table_args__ = (
        Index("ix_osm_ingestion_cells_status", "batch_key", "status"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    batch_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    cell_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    parent_cell_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    depth: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    min_lon: Mapped[float] = mapped_column(Double, nullable=False)
    min_lat: Mapped[float] = mapped_column(Double, nullable=False)
    max_lon: Mapped[float] = mapped_column(Double, nullable=False)
    max_lat: Mapped[float] = mapped_column(Double, nullable=False)
    state_hint: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    extracted_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_ways: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_ways: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_ways: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lifecycle_skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class StagedOsmWay(StagingBase):
    __tablename__ = "osm_staged_ways"
    __table_args__ = (
        Index("ix_osm_staged_ways_status", "batch_key", "validation_status", "promoted_at"),
        Index("ix_osm_staged_ways_highway", "batch_key", "highway"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    batch_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    osm_type: Mapped[str] = mapped_column(String(16), primary_key=True, default="way")
    osm_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_cell_id: Mapped[str] = mapped_column(String(64), nullable=False)
    edit_timestamp: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    osm_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    minor_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    highway: Mapped[str] = mapped_column(String(64), nullable=False)
    network_layer: Mapped[str] = mapped_column(String(24), nullable=False)
    validation_status: Mapped[str] = mapped_column(String(24), nullable=False, default="valid")
    rejection_reason: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    wkt_geometry: Mapped[str] = mapped_column(
        Text().with_variant(MySQLLONGTEXT(), "mysql"), nullable=False
    )
    min_lon: Mapped[float] = mapped_column(Double, nullable=False)
    min_lat: Mapped[float] = mapped_column(Double, nullable=False)
    max_lon: Mapped[float] = mapped_column(Double, nullable=False)
    max_lat: Mapped[float] = mapped_column(Double, nullable=False)
    raw_tags_json: Mapped[str] = mapped_column(
        Text().with_variant(MySQLLONGTEXT(), "mysql"), nullable=False
    )
    promoted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class StagingStore:
    """Thread-safe repository over an isolated staging database (SQLite or MySQL)."""

    def __init__(self, db_url: str):
        from ...schema_safety import require_schema_bootstrap_enabled

        require_schema_bootstrap_enabled("OSM staging schema initialization")
        self.db_url = db_url
        self.engine = create_engine(db_url, future=True)
        self._Session = sessionmaker(bind=self.engine, future=True)
        StagingBase.metadata.create_all(self.engine)

    def close(self) -> None:
        self.engine.dispose()

    def session(self) -> Session:
        return self._Session()

    def upsert_batch(
        self,
        *,
        batch_key: str,
        import_batch_id: str,
        provider: str,
        snapshot_timestamp: str,
        highway_filter: str,
        grid_step_deg: float,
        status: str,
        total_cells: int,
        notes: Optional[str] = None,
    ) -> None:
        with self.session() as s:
            with s.begin():
                row = s.get(StagedIngestionBatch, batch_key)
                if row is None:
                    s.add(
                        StagedIngestionBatch(
                            batch_key=batch_key,
                            import_batch_id=import_batch_id,
                            provider=provider,
                            snapshot_timestamp=snapshot_timestamp,
                            highway_filter=highway_filter,
                            grid_step_deg=grid_step_deg,
                            status=status,
                            total_cells=total_cells,
                            notes=notes,
                        )
                    )
                else:
                    row.status = status
                    row.total_cells = total_cells
                    row.snapshot_timestamp = snapshot_timestamp
                    if notes is not None:
                        row.notes = notes

    def seed_cells_if_missing(self, batch_key: str, cells: Sequence[GridCell]) -> int:
        with self.session() as s:
            with s.begin():
                existing_ids = set(
                    s.execute(
                        select(StagedIngestionCell.cell_id).where(
                            StagedIngestionCell.batch_key == batch_key
                        )
                    ).scalars()
                )
                added = 0
                for c in cells:
                    if c.cell_id in existing_ids:
                        continue
                    s.add(
                        StagedIngestionCell(
                            batch_key=batch_key,
                            cell_id=c.cell_id,
                            parent_cell_id=c.parent_cell_id,
                            depth=c.depth,
                            min_lon=c.min_lon,
                            min_lat=c.min_lat,
                            max_lon=c.max_lon,
                            max_lat=c.max_lat,
                            state_hint=c.state_hint,
                            status="pending",
                        )
                    )
                    added += 1
                return added

    def record_cell_outcome(
        self,
        *,
        batch_key: str,
        cell: GridCell,
        status: str,
        extracted_rows: int = 0,
        valid_ways: int = 0,
        duplicate_ways: int = 0,
        rejected_ways: int = 0,
        lifecycle_skipped: int = 0,
        last_error: Optional[str] = None,
    ) -> None:
        with self.session() as s:
            with s.begin():
                row = s.get(StagedIngestionCell, (batch_key, cell.cell_id))
                if row is None:
                    row = StagedIngestionCell(
                        batch_key=batch_key,
                        cell_id=cell.cell_id,
                        parent_cell_id=cell.parent_cell_id,
                        depth=cell.depth,
                        min_lon=cell.min_lon,
                        min_lat=cell.min_lat,
                        max_lon=cell.max_lon,
                        max_lat=cell.max_lat,
                        state_hint=cell.state_hint,
                    )
                    s.add(row)
                row.status = status
                row.extracted_rows = extracted_rows
                row.valid_ways = valid_ways
                row.duplicate_ways = duplicate_ways
                row.rejected_ways = rejected_ways
                row.lifecycle_skipped = lifecycle_skipped
                row.attempts = int(row.attempts or 0) + 1
                row.last_error = last_error[:1000] if last_error else None
                row.processed_at = _utc_now()

    def stage_ways(
        self,
        batch_key: str,
        source_cell_id: str,
        items: Sequence[Dict[str, object]],
    ) -> Tuple[int, int]:
        """Idempotently stage ways keyed by `(batch_key, osm_type, osm_id)`. Returns `(inserted, dedup_skipped)`."""
        if not items:
            return 0, 0
        dedup_local: Dict[Tuple[str, int], Dict[str, object]] = {}
        for item in items:
            key = (str(item["osm_type"]).lower(), int(item["osm_id"]))
            dedup_local[key] = item

        inserted = 0
        dedup_skipped = len(items) - len(dedup_local)
        way_ids = [k[1] for k in dedup_local.keys()]

        with self.session() as s:
            with s.begin():
                existing = {
                    (r.osm_type, int(r.osm_id))
                    for r in s.execute(
                        select(StagedOsmWay).where(
                            StagedOsmWay.batch_key == batch_key,
                            StagedOsmWay.osm_id.in_(way_ids),
                        )
                    ).scalars()
                }
                for (otype, oid), item in dedup_local.items():
                    if (otype, oid) in existing:
                        dedup_skipped += 1
                        continue
                    s.add(
                        StagedOsmWay(
                            batch_key=batch_key,
                            osm_type=otype,
                            osm_id=oid,
                            source_cell_id=source_cell_id,
                            edit_timestamp=item.get("edit_timestamp"),
                            osm_version=item.get("osm_version"),
                            minor_version=item.get("minor_version"),
                            highway=str(item["highway"]),
                            network_layer=str(item["network_layer"]),
                            validation_status=str(item.get("validation_status", "valid")),
                            rejection_reason=item.get("rejection_reason"),
                            wkt_geometry=str(item["wkt_geometry"]),
                            min_lon=float(item["min_lon"]),
                            min_lat=float(item["min_lat"]),
                            max_lon=float(item["max_lon"]),
                            max_lat=float(item["max_lat"]),
                            raw_tags_json=str(item["raw_tags_json"]),
                        )
                    )
                    inserted += 1
        return inserted, dedup_skipped

    def validation_summary(self, batch_key: str) -> Dict[str, object]:
        with self.session() as s:
            by_status = dict(
                s.execute(
                    select(StagedOsmWay.validation_status, func.count())
                    .where(StagedOsmWay.batch_key == batch_key)
                    .group_by(StagedOsmWay.validation_status)
                ).all()
            )
            by_highway = dict(
                s.execute(
                    select(StagedOsmWay.highway, func.count())
                    .where(
                        StagedOsmWay.batch_key == batch_key,
                        StagedOsmWay.validation_status == "valid",
                    )
                    .group_by(StagedOsmWay.highway)
                ).all()
            )
            by_layer = dict(
                s.execute(
                    select(StagedOsmWay.network_layer, func.count())
                    .where(
                        StagedOsmWay.batch_key == batch_key,
                        StagedOsmWay.validation_status == "valid",
                    )
                    .group_by(StagedOsmWay.network_layer)
                ).all()
            )
            cells_by_status = dict(
                s.execute(
                    select(StagedIngestionCell.status, func.count())
                    .where(StagedIngestionCell.batch_key == batch_key)
                    .group_by(StagedIngestionCell.status)
                ).all()
            )
            return {
                "batch_key": batch_key,
                "staged_ways_by_status": {k: int(v) for k, v in by_status.items()},
                "valid_ways_by_layer": {k: int(v) for k, v in by_layer.items()},
                "valid_ways_by_highway": {k: int(v) for k, v in by_highway.items()},
                "cells_by_status": {k: int(v) for k, v in cells_by_status.items()},
            }

    def iter_valid_unpromoted_ways(
        self, batch_key: str, *, include_already_promoted: bool = False, chunk_size: int = 500
    ) -> Iterator[List[StagedOsmWay]]:
        last_id = -1
        while True:
            with self.session() as s:
                stmt = (
                    select(StagedOsmWay)
                    .where(
                        StagedOsmWay.batch_key == batch_key,
                        StagedOsmWay.validation_status == "valid",
                        StagedOsmWay.osm_id > last_id,
                    )
                    .order_by(StagedOsmWay.osm_id.asc())
                    .limit(chunk_size)
                )
                if not include_already_promoted:
                    stmt = stmt.where(StagedOsmWay.promoted_at.is_(None))
                rows = list(s.execute(stmt).scalars())
                if not rows:
                    break
                for r in rows:
                    s.expunge(r)
                last_id = int(rows[-1].osm_id)
                yield rows

    def mark_promoted(self, batch_key: str, osm_ids: Sequence[int]) -> None:
        if not osm_ids:
            return
        now = _utc_now()
        with self.session() as s:
            with s.begin():
                rows = s.execute(
                    select(StagedOsmWay).where(
                        StagedOsmWay.batch_key == batch_key,
                        StagedOsmWay.osm_id.in_(list(osm_ids)),
                    )
                ).scalars()
                for row in rows:
                    row.promoted_at = now
