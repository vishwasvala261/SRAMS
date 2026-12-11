"""Road Inspection, normalized Damage/Hazard selections, Photograph metadata, and sequence counter models."""

from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class InspectionIdCounter(Base):
    """Per-department atomic sequence counter for unique Inspection IDs."""

    __tablename__ = "inspection_id_counters"
    __table_args__ = ({"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},)

    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="RESTRICT", onupdate="CASCADE"),
        primary_key=True,
    )
    last_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Inspection(Base):
    __tablename__ = "inspections"
    __table_args__ = (
        UniqueConstraint("inspection_id", name="uq_inspections_inspection_id"),
        UniqueConstraint("submitted_assignment_key", name="uq_inspections_submitted_assignment"),
        Index("ix_inspections_department_id", "department_id"),
        Index("ix_inspections_engineer_id", "engineer_id"),
        Index("ix_inspections_status", "status"),
        Index("ix_inspections_dept_status", "department_id", "status"),
        Index("ix_inspections_road_id", "road_id"),
        Index("ix_inspections_assignment_id", "assignment_id"),
        Index("ix_inspections_road_segment_id", "road_segment_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    inspection_id: Mapped[str] = mapped_column(String(32), nullable=False)
    assignment_id: Mapped[Optional[str]] = mapped_column(
        String(32),
        ForeignKey(
            "inspection_assignments.assignment_id",
            name="fk_inspections_assignment_id",
            ondelete="SET NULL",
            onupdate="CASCADE",
        ),
        nullable=True,
    )
    submitted_assignment_key: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    engineer_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("engineers.engineer_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(String(16), nullable=False, default="DRAFT")
    initiated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Section B - Road Information (temporary manual entry; ready for Road Management integration)
    road_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    road_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    road_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    additional_location_details: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    road_segment_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(
            "road_segments.segment_id",
            name="fk_inspections_road_segment",
            ondelete="SET NULL",
            onupdate="CASCADE",
        ),
        nullable=True,
    )
    latitude: Mapped[Optional[float]] = mapped_column(Double, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Double, nullable=True)
    location_match_status: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    location_source: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    admin_region_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    admin_region_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    match_distance_m: Mapped[Optional[float]] = mapped_column(Double, nullable=True)
    actual_latitude: Mapped[Optional[float]] = mapped_column(Double, nullable=True)
    actual_longitude: Mapped[Optional[float]] = mapped_column(Double, nullable=True)
    actual_gps_accuracy_m: Mapped[Optional[float]] = mapped_column(Double, nullable=True)
    actual_location_captured_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    actual_location_source: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    assigned_actual_distance_m: Mapped[Optional[float]] = mapped_column(Double, nullable=True)
    actual_location_review_status: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)

    # Section D - Damage Assessment
    is_damage_present: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    damage_severity: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    other_damage_type: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    damage_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Section E - Safety Assessment
    safety_condition: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    other_safety_hazard: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    safety_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Section F - Maintenance Planning
    proposed_maintenance_action: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    other_maintenance_action: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    proposed_maintenance_deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    maintenance_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Section G - Recommended Priority (distinct from future calculated priority)
    recommended_priority: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    priority_justification: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    calculated_priority: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    damage_types: Mapped[List["InspectionDamageType"]] = relationship(
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="InspectionDamageType.id",
    )
    safety_hazards: Mapped[List["InspectionSafetyHazard"]] = relationship(
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="InspectionSafetyHazard.id",
    )
    photographs: Mapped[List["InspectionPhotograph"]] = relationship(
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="InspectionPhotograph.display_order, InspectionPhotograph.id",
    )


class InspectionDamageType(Base):
    __tablename__ = "inspection_damage_types"
    __table_args__ = (
        UniqueConstraint("inspection_id", "damage_type", name="uq_insp_damage_type"),
        Index("ix_insp_damage_types_insp_id", "inspection_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    inspection_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("inspections.inspection_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    damage_type: Mapped[str] = mapped_column(String(80), nullable=False)

    inspection: Mapped["Inspection"] = relationship(back_populates="damage_types")


class InspectionSafetyHazard(Base):
    __tablename__ = "inspection_safety_hazards"
    __table_args__ = (
        UniqueConstraint("inspection_id", "hazard_type", name="uq_insp_safety_hazard"),
        Index("ix_insp_safety_hazards_insp_id", "inspection_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    inspection_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("inspections.inspection_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    hazard_type: Mapped[str] = mapped_column(String(80), nullable=False)

    inspection: Mapped["Inspection"] = relationship(back_populates="safety_hazards")


class InspectionPhotograph(Base):
    __tablename__ = "inspection_photographs"
    __table_args__ = (
        UniqueConstraint("photo_id", name="uq_insp_photos_photo_id"),
        CheckConstraint("file_size_bytes > 0", name="ck_insp_photos_size"),
        Index("ix_insp_photos_inspection_id", "inspection_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    photo_id: Mapped[str] = mapped_column(String(36), nullable=False)
    inspection_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("inspections.inspection_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    engineer_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("engineers.engineer_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    inspection: Mapped["Inspection"] = relationship(back_populates="photographs")
