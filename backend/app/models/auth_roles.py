"""SQLAlchemy models for Civil Engineer accounts, maintenance actions, and token revocation."""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _uuid() -> str:
    return str(uuid.uuid4())


class RevokedAuthToken(Base):
    __tablename__ = "revoked_auth_tokens"
    __table_args__ = (
        Index("ix_revoked_tokens_expires", "expires_at"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    token_subject: Mapped[str] = mapped_column(String(128), nullable=False)
    role_type: Mapped[str] = mapped_column(String(32), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )


class CivilEngineer(Base):
    __tablename__ = "civil_engineers"
    __table_args__ = (
        UniqueConstraint("engineer_code", name="uq_civil_engineers_code"),
        UniqueConstraint("email", name="uq_civil_engineers_email"),
        Index("ix_civil_engineers_dept", "department_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    engineer_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    engineer_code: Mapped[str] = mapped_column(String(32), nullable=False)
    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    designation: Mapped[str] = mapped_column(
        String(100), nullable=False, default="Municipal Civil Engineer"
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    assigned_region_ids_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
        onupdate=_utc_now,
    )


class RoadMaintenanceAction(Base):
    __tablename__ = "road_maintenance_actions"
    __table_args__ = (
        Index("ix_road_maint_segment", "segment_id"),
        Index("ix_road_maint_status", "work_status"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    action_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    segment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("road_segments.segment_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    department_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    assigned_engineer_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    scheduled_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    previous_condition: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    new_condition: Mapped[str] = mapped_column(String(16), nullable=False)
    previous_priority: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    new_priority: Mapped[str] = mapped_column(String(24), nullable=False)
    work_status: Mapped[str] = mapped_column(String(32), nullable=False, default="reported")
    inspection_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_original_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    evidence_redacted_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    evidence_privacy_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
