"""National GIS SQLAlchemy models (pan-India OSM hierarchy, segments, reports, privacy)."""

import hashlib
import os
import re
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    inspect as sa_inspect,
)
from sqlalchemy.dialects.mysql import VARCHAR as MySQLVARCHAR
from sqlalchemy.orm import Mapped, defer, mapped_column, relationship

from ..database import Base
from .gis_types import GeometryColumn, register_mysql_spatial_index


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _uuid() -> str:
    return str(uuid.uuid4())


def _mysql_table_opts(large_table: bool = False) -> dict:
    opts = {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"}
    if large_table:
        data_dir = os.environ.get("GIS_MYSQL_DATA_DIRECTORY", "").strip()
        if data_dir:
            opts["mysql_data_directory"] = data_dir.replace("\\", "/")
    return opts


class GisImportBatch(Base):
    __tablename__ = "gis_import_batches"
    __table_args__ = (
        Index("ix_gis_import_batches_status", "processing_status"),
        Index("ix_gis_import_batches_partition", "partition_key"),
        _mysql_table_opts(large_table=False),
    )

    import_batch_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="geofabrik_osm")
    source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    source_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    file_checksum: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    region_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    partition_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="running")
    total_objects: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    inserted_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    updated_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    archived_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    checkpoint_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    start_time: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
    completion_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class AdminRegion(Base):
    __tablename__ = "admin_regions"
    __table_args__ = (
        UniqueConstraint("osm_relation_id", name="uq_admin_regions_osm_relation_id"),
        Index("ix_admin_regions_parent", "parent_region_id"),
        Index("ix_admin_regions_type", "region_type"),
        Index("ix_admin_regions_name_key", "name_key"),
        Index("ix_admin_regions_lgd_code", "lgd_code"),
        Index("ix_admin_regions_activation", "activation_status"),
        Index("ix_admin_regions_bbox", "min_lon", "max_lon", "min_lat", "max_lat"),
        _mysql_table_opts(large_table=True),
    )

    region_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    name_key: Mapped[str] = mapped_column(String(200), nullable=False)
    region_type: Mapped[str] = mapped_column(String(32), nullable=False)
    admin_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    parent_region_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("admin_regions.region_id"), nullable=True
    )
    country_code: Mapped[str] = mapped_column(String(8), nullable=False, default="IN")
    osm_relation_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    lgd_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    lgd_match_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unmatched")
    geometry: Mapped[str] = mapped_column(GeometryColumn("GEOMETRY", srid=4326), nullable=False)
    min_lon: Mapped[float] = mapped_column(Float(precision=53), nullable=False)
    min_lat: Mapped[float] = mapped_column(Float(precision=53), nullable=False)
    max_lon: Mapped[float] = mapped_column(Float(precision=53), nullable=False)
    max_lat: Mapped[float] = mapped_column(Float(precision=53), nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="OpenStreetMap")
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    activation_status: Mapped[str] = mapped_column(String(24), nullable=False, default="inactive")
    activated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    import_batch_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("gis_import_batches.import_batch_id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now(), onupdate=_utc_now
    )


def generate_road_code(
    *,
    source_system: Optional[str] = None,
    external_road_id: Optional[str] = None,
    road_id: Optional[str] = None,
) -> str:
    """Generate a unique, region-agnostic human-readable SRAMS parent road code."""
    src = re.sub(r"[^A-Z0-9]+", "", (source_system or "RD").upper()) or "RD"
    if external_road_id is not None and str(external_road_id).strip():
        ext_raw = str(external_road_id).strip()
        ext_clean = re.sub(r"[^A-Za-z0-9._-]+", "", ext_raw)
        candidate = f"SRAMS-{src}-{ext_clean}"
        if len(candidate) <= 64 and ext_clean:
            return candidate
        digest = hashlib.sha1(f"{src}:{ext_raw}".encode("utf-8")).hexdigest()[:16].upper()
        return f"SRAMS-{src}-{digest}"
    token = (road_id or _uuid()).replace("-", "")[:12].upper()
    return f"SRAMS-{src}-{token}"


def _default_road_code(context) -> str:
    params = context.get_current_parameters() if context is not None else {}
    return generate_road_code(
        source_system=params.get("source_system") or "RD",
        external_road_id=params.get("external_road_id"),
        road_id=params.get("road_id"),
    )


class RoadCorridor(Base):
    """Parent road entity (corridor / logical road) owning 0..N physical RoadSegments."""

    __tablename__ = "road_corridors"
    __table_args__ = (
        UniqueConstraint("road_code", name="uq_road_corridors_road_code"),
        UniqueConstraint("source_system", "external_road_id", name="uq_road_corridors_source_ext"),
        Index("ix_road_corridors_road_name", "road_name"),
        Index("ix_road_corridors_road_type", "road_type"),
        Index("ix_road_corridors_region", "region_id"),
        Index("ix_road_corridors_state", "state_region_id"),
        Index("ix_road_corridors_district", "district_region_id"),
        Index("ix_road_corridors_municipality", "municipality_region_id"),
        Index("ix_road_corridors_active", "active"),
        Index("ix_road_corridors_bbox", "min_lon", "max_lon", "min_lat", "max_lat"),
        {**_mysql_table_opts(large_table=False), "mysql_collate": "utf8mb4_0900_ai_ci"},
    )

    road_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    road_code: Mapped[str] = mapped_column(String(64), nullable=False, default=_default_road_code)
    road_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    road_name_mr: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    road_name_gu: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    region_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(
            "admin_regions.region_id",
            name="fk_road_corridors_region",
            ondelete="SET NULL",
            onupdate="CASCADE",
        ),
        nullable=True,
    )
    country_region_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(
            "admin_regions.region_id",
            name="fk_road_corridors_country",
            ondelete="SET NULL",
            onupdate="CASCADE",
        ),
        nullable=True,
    )
    state_region_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(
            "admin_regions.region_id",
            name="fk_road_corridors_state",
            ondelete="SET NULL",
            onupdate="CASCADE",
        ),
        nullable=True,
    )
    district_region_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(
            "admin_regions.region_id",
            name="fk_road_corridors_district",
            ondelete="SET NULL",
            onupdate="CASCADE",
        ),
        nullable=True,
    )
    subdistrict_region_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(
            "admin_regions.region_id",
            name="fk_road_corridors_subdistrict",
            ondelete="SET NULL",
            onupdate="CASCADE",
        ),
        nullable=True,
    )
    municipality_region_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(
            "admin_regions.region_id",
            name="fk_road_corridors_municipality",
            ondelete="SET NULL",
            onupdate="CASCADE",
        ),
        nullable=True,
    )

    source_system: Mapped[str] = mapped_column(String(32), nullable=False, default="osm")
    external_road_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    road_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    geometry: Mapped[Optional[str]] = mapped_column(GeometryColumn("GEOMETRY", srid=4326), nullable=True)
    min_lon: Mapped[Optional[float]] = mapped_column(Float(precision=53), nullable=True)
    min_lat: Mapped[Optional[float]] = mapped_column(Float(precision=53), nullable=True)
    max_lon: Mapped[Optional[float]] = mapped_column(Float(precision=53), nullable=True)
    max_lat: Mapped[Optional[float]] = mapped_column(Float(precision=53), nullable=True)

    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now(), onupdate=_utc_now
    )

    segments: Mapped[List["RoadSegment"]] = relationship(
        "RoadSegment",
        back_populates="road",
        foreign_keys="[RoadSegment.road_id]",
    )


class RoadSegment(Base):
    __tablename__ = "road_segments"
    __table_args__ = (
        UniqueConstraint("segment_key", name="uq_road_segments_segment_key"),
        Index("ix_road_segments_road_id", "road_id"),
        Index("ix_road_segments_road_name", "road_name"),
        Index("ix_road_segments_highway", "highway"),
        Index("ix_road_segments_layer", "network_layer"),
        Index("ix_road_segments_state", "state_region_id"),
        Index("ix_road_segments_district", "district_region_id"),
        Index("ix_road_segments_municipality", "municipality_region_id"),
        Index("ix_road_segments_condition", "condition"),
        Index("ix_road_segments_priority", "maintenance_priority"),
        Index("ix_road_segments_active", "active"),
        Index("ix_road_segments_primary_way", "primary_osm_way_id"),
        Index("ix_road_segments_bbox", "min_lon", "max_lon", "min_lat", "max_lat"),
        _mysql_table_opts(large_table=True),
    )

    segment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    road_id: Mapped[Optional[str]] = mapped_column(
        String(36).with_variant(
            MySQLVARCHAR(36, collation="utf8mb4_0900_ai_ci"), "mysql"
        ),
        ForeignKey(
            "road_corridors.road_id",
            name="fk_road_segments_road_corridor",
            ondelete="SET NULL",
            onupdate="CASCADE",
        ),
        nullable=True,
    )
    segment_key: Mapped[str] = mapped_column(String(64), nullable=False)
    road_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    road_ref: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    osm_way_ids: Mapped[str] = mapped_column(Text, nullable=False)
    primary_osm_way_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    highway: Mapped[str] = mapped_column(String(40), nullable=False)
    network_layer: Mapped[str] = mapped_column(String(24), nullable=False, default="motorable")
    surface: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    smoothness: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    width_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lanes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    maxspeed: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    oneway: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    access: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    bridge: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    tunnel: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    layer: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    service_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    geometry: Mapped[str] = mapped_column(GeometryColumn("GEOMETRY", srid=4326), nullable=False)
    min_lon: Mapped[float] = mapped_column(Float(precision=53), nullable=False)
    min_lat: Mapped[float] = mapped_column(Float(precision=53), nullable=False)
    max_lon: Mapped[float] = mapped_column(Float(precision=53), nullable=False)
    max_lat: Mapped[float] = mapped_column(Float(precision=53), nullable=False)
    segment_length_m: Mapped[float] = mapped_column(Float(precision=53), nullable=False)

    country_code: Mapped[str] = mapped_column(String(8), nullable=False, default="IN")
    country_region_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("admin_regions.region_id"), nullable=True
    )
    state_region_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("admin_regions.region_id"), nullable=True
    )
    district_region_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("admin_regions.region_id"), nullable=True
    )
    subdistrict_region_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("admin_regions.region_id"), nullable=True
    )
    municipality_region_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("admin_regions.region_id"), nullable=True
    )

    condition: Mapped[str] = mapped_column(String(16), nullable=False, default="grey")
    assessment_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unverified"
    )
    report_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_assessed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    maintenance_priority_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    maintenance_priority: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unassessed"
    )
    geometry_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    import_batch_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("gis_import_batches.import_batch_id"), nullable=True
    )
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now(), onupdate=_utc_now
    )

    road: Mapped[Optional["RoadCorridor"]] = relationship(
        "RoadCorridor",
        back_populates="segments",
        foreign_keys=[road_id],
    )


class RoadSegmentSource(Base):
    __tablename__ = "road_segment_sources"
    __table_args__ = (
        Index("ix_road_segment_sources_segment", "segment_id"),
        Index("ix_road_segment_sources_way", "osm_way_id"),
        _mysql_table_opts(large_table=True),
    )

    source_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    segment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("road_segments.segment_id"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="osm_way")
    osm_way_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    start_node_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    end_node_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    node_ids_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_tags_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    import_batch_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("gis_import_batches.import_batch_id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )


class RoadWayMetadata(Base):
    """
    Searchable multilingual, alias, and normalized highway reference metadata keyed per OSM way.
    Stored separately so existing `road_segments` UUIDs, geometries, and D: tablespaces remain untouched.
    """

    __tablename__ = "road_way_metadata"
    __table_args__ = (
        Index("ix_road_way_metadata_raw_ref", "raw_ref"),
        Index("ix_road_way_metadata_norm_refs", "normalized_refs"),
        Index("ix_road_way_metadata_name", "name"),
        Index("ix_road_way_metadata_alt_name", "alt_name"),
        _mysql_table_opts(large_table=False),
    )

    osm_way_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    name_en: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    name_mr: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    official_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    alt_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    alt_name_mr: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    short_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    loc_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    old_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    raw_ref: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    ref_old: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    int_ref: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    normalized_refs: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    normalized_aliases: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    search_text: Mapped[str] = mapped_column(Text, nullable=False)
    extra_tags_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now(), onupdate=_utc_now
    )


class RoadSegmentRelationship(Base):
    __tablename__ = "road_segment_relationships"
    __table_args__ = (
        Index("ix_road_segment_rel_old", "old_segment_id"),
        Index("ix_road_segment_rel_new", "new_segment_id"),
        _mysql_table_opts(large_table=False),
    )

    relationship_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    old_segment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("road_segments.segment_id"), nullable=False
    )
    new_segment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("road_segments.segment_id"), nullable=False
    )
    relationship_type: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )


class GisSourceMapping(Base):
    __tablename__ = "gis_source_mappings"
    __table_args__ = (
        UniqueConstraint(
            "entity_type", "source_system", "external_id", name="uq_gis_source_mapping_ext"
        ),
        Index("ix_gis_source_mappings_srams", "srams_id"),
        _mysql_table_opts(large_table=False),
    )

    mapping_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    srams_id: Mapped[str] = mapped_column(String(36), nullable=False)
    source_system: Mapped[str] = mapped_column(String(32), nullable=False)
    external_id: Mapped[str] = mapped_column(String(64), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now(), onupdate=_utc_now
    )


class RoadAssessment(Base):
    __tablename__ = "road_assessments"
    __table_args__ = (
        Index("ix_road_assessments_segment", "segment_id"),
        Index("ix_road_assessments_assessed_at", "assessed_at"),
        _mysql_table_opts(large_table=False),
    )

    assessment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    segment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("road_segments.segment_id"), nullable=False
    )
    condition: Mapped[str] = mapped_column(String(16), nullable=False)
    assessment_status: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unique_damage_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    priority_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    maintenance_priority: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unassessed"
    )
    algorithm_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1")
    assessed_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )


class CitizenReport(Base):
    __tablename__ = "citizen_reports"
    __table_args__ = (
        Index("ix_citizen_reports_citizen", "citizen_id"),
        Index("ix_citizen_reports_segment", "segment_id"),
        Index("ix_citizen_reports_road", "road_id"),
        Index("ix_citizen_reports_duplicate_group", "duplicate_group_id"),
        Index("ix_citizen_reports_lat_lon", "latitude", "longitude"),
        Index("ix_citizen_reports_complaint_status", "complaint_status"),
        _mysql_table_opts(large_table=False),
    )

    report_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    citizen_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("citizens.citizen_id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
    )
    segment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("road_segments.segment_id"), nullable=True
    )
    road_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("road_corridors.road_id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
    )
    latitude: Mapped[float] = mapped_column(Float(precision=53), nullable=False)
    longitude: Mapped[float] = mapped_column(Float(precision=53), nullable=False)
    location_accuracy_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    camera_bearing_deg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    captured_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now(), onupdate=_utc_now
    )
    original_image_storage_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    processed_image_storage_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    perceptual_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    complaint_status: Mapped[str] = mapped_column(String(32), nullable=False, default="SUBMITTED")
    matching_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    match_distance_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    duplicate_group_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    duplicate_of_report_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("citizen_reports.report_id"), nullable=True
    )
    privacy_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class AiDetectionResult(Base):
    __tablename__ = "ai_detection_results"
    __table_args__ = (
        Index("ix_ai_detection_results_report", "report_id"),
        Index("ix_ai_detection_results_attachment", "attachment_id"),
        Index("ix_ai_detection_results_segment", "segment_id"),
        _mysql_table_opts(large_table=False),
    )

    detection_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("citizen_reports.report_id"), nullable=False
    )
    attachment_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    image_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    segment_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float(precision=53), nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float(precision=53), nullable=True)
    damage_type: Mapped[str] = mapped_column(String(64), nullable=False)
    class_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bounding_box: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    area_percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    extent: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    severity_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )


class ImagePrivacyRecord(Base):
    __tablename__ = "image_privacy_records"
    __table_args__ = (
        Index("ix_image_privacy_records_report", "report_id"),
        _mysql_table_opts(large_table=False),
    )

    privacy_record_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("citizen_reports.report_id"), nullable=False
    )
    processor_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1")
    faces_detected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    plates_detected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    redaction_applied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    original_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    redacted_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )


# Attach MySQL-only SPATIAL INDEX creation hooks
register_mysql_spatial_index(AdminRegion.__table__, "sx_admin_regions_geometry")
register_mysql_spatial_index(RoadSegment.__table__, "sx_road_segments_geometry")


def has_road_corridor_schema(session) -> bool:
    """Return True only when both `road_corridors` and `road_segments.road_id` exist in the active DB."""
    try:
        bind = session.get_bind()
        insp = sa_inspect(bind)
        if not insp.has_table("road_corridors") or not insp.has_table("road_segments"):
            return False
        cols = {str(col.get("name", "")).lower() for col in insp.get_columns("road_segments")}
        return "road_id" in cols
    except Exception:
        return False


def road_segment_load_options(session) -> tuple:
    """Defer `RoadSegment.road_id` on pre-015 schemas so segment queries never fail with unknown-column errors."""
    if has_road_corridor_schema(session):
        return ()
    return (defer(RoadSegment.road_id),)


def safe_segment_road_id(seg: RoadSegment) -> Optional[str]:
    """Read `seg.road_id` without triggering lazy SQL on deferred pre-015 schemas."""
    try:
        state = sa_inspect(seg)
        if "road_id" in state.unloaded:
            return None
        return getattr(seg, "road_id", None)
    except Exception:
        return None
