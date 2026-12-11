"""Inspection Assignment, In-App Notification, Assignment Activity History, and Sequence Counter models."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Double,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

ASSIGNMENT_STATUS_PENDING = "Pending"
ASSIGNMENT_STATUS_COMPLETED = "Completed"


class AssignmentIdCounter(Base):
    """Per-department atomic sequence counter for Assignment IDs (ASGN-{YY}{STATE}-{SEQ:04d})."""

    __tablename__ = "assignment_id_counters"
    __table_args__ = ({"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},)

    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="RESTRICT", onupdate="CASCADE"),
        primary_key=True,
    )
    last_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class InspectionAssignment(Base):
    __tablename__ = "inspection_assignments"
    __table_args__ = (
        UniqueConstraint("assignment_id", name="uq_assignments_assignment_id"),
        UniqueConstraint("active_road_key", name="uq_assignments_active_road_key"),
        UniqueConstraint("completed_report_id", name="uq_assignments_completed_report_id"),
        Index("ix_assignments_department_id", "department_id"),
        Index("ix_assignments_engineer_id", "assigned_engineer_id"),
        Index("ix_assignments_road_id", "normalized_road_id"),
        Index("ix_assignments_status", "status"),
        Index("ix_assignments_deadline", "deadline"),
        Index("ix_assignments_dept_status_deadline", "department_id", "status", "deadline"),
        Index("ix_assignments_road_segment_id", "road_segment_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    assignment_id: Mapped[str] = mapped_column(String(32), nullable=False)
    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    road_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    normalized_road_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    road_name: Mapped[str] = mapped_column(String(150), nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    road_segment_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(
            "road_segments.segment_id",
            name="fk_assignments_road_segment",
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

    assigned_engineer_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("engineers.engineer_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    created_by_admin_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("administrators.administration_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )

    deadline: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=ASSIGNMENT_STATUS_PENDING)

    # MySQL-compatible partial uniqueness guard: holds normalized Road ID while Pending, NULL once Completed.
    active_road_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_report_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    history: Mapped[List["AssignmentActivityHistory"]] = relationship(
        back_populates="assignment",
        cascade="all, delete-orphan",
        order_by="AssignmentActivityHistory.created_at.desc(), AssignmentActivityHistory.id.desc()",
    )


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("notification_id", name="uq_notifications_notification_id"),
        Index("ix_notifications_recipient", "recipient_type", "recipient_id", "is_read", "created_at"),
        Index("ix_notifications_department_id", "department_id"),
        Index("ix_notifications_assignment_id", "assignment_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    notification_id: Mapped[str] = mapped_column(String(36), nullable=False)
    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    recipient_type: Mapped[str] = mapped_column(String(16), nullable=False)  # ENGINEER | ADMIN
    recipient_id: Mapped[str] = mapped_column(String(32), nullable=False)

    assignment_id: Mapped[Optional[str]] = mapped_column(
        String(32),
        ForeignKey("inspection_assignments.assignment_id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
    )
    related_inspection_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    notification_type: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    action_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class AssignmentActivityHistory(Base):
    __tablename__ = "assignment_activity_history"
    __table_args__ = (
        UniqueConstraint("activity_id", name="uq_assignment_activity_id"),
        Index("ix_assignment_activity_assignment_id", "assignment_id", "created_at"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    activity_id: Mapped[str] = mapped_column(String(36), nullable=False)
    assignment_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("inspection_assignments.assignment_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    actor_type: Mapped[str] = mapped_column(String(16), nullable=False)  # ADMIN | ENGINEER
    actor_id: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    action_type: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    old_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    new_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    assignment: Mapped["InspectionAssignment"] = relationship(back_populates="history")
