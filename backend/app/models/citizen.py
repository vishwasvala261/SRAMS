"""SQLAlchemy models for the SRAMS Citizen Database Module."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _uuid() -> str:
    return str(uuid.uuid4())


CITIZEN_STATUS_ACTIVE = "ACTIVE"
CITIZEN_STATUS_DISABLED = "DISABLED"

COMPLAINT_STATUS_SUBMITTED = "SUBMITTED"
COMPLAINT_STATUS_UNDER_REVIEW = "UNDER_REVIEW"
COMPLAINT_STATUS_ASSIGNED = "ASSIGNED"
COMPLAINT_STATUS_IN_PROGRESS = "IN_PROGRESS"
COMPLAINT_STATUS_RESOLVED = "RESOLVED"
COMPLAINT_STATUS_REJECTED = "REJECTED"


class Citizen(Base):
    """Registered citizen account."""

    __tablename__ = "citizens"
    __table_args__ = (
        UniqueConstraint("email", name="uq_citizens_email"),
        Index("ix_citizens_status", "account_status"),
        Index("ix_citizens_mobile", "mobile_number"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    citizen_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(20), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    account_status: Mapped[str] = mapped_column(String(16), nullable=False, default=CITIZEN_STATUS_ACTIVE)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now(), onupdate=_utc_now
    )

    sessions: Mapped[List["CitizenSession"]] = relationship(
        back_populates="citizen", cascade="all, delete-orphan"
    )
    notifications: Mapped[List["CitizenNotification"]] = relationship(
        back_populates="citizen", cascade="all, delete-orphan"
    )


class CitizenSession(Base):
    """Server-side session store backing HTTP-only Citizen session cookies."""

    __tablename__ = "citizen_sessions"
    __table_args__ = (
        UniqueConstraint("session_token_hash", name="uq_citizen_sessions_token_hash"),
        Index("ix_citizen_sessions_citizen_id", "citizen_id"),
        Index("ix_citizen_sessions_expires_at", "expires_at"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    citizen_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("citizens.citizen_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, default=None)

    citizen: Mapped["Citizen"] = relationship(back_populates="sessions")


class CitizenReportAttachment(Base):
    """Photograph attachment metadata for a citizen road complaint."""

    __tablename__ = "citizen_report_attachments"
    __table_args__ = (
        Index("ix_citizen_report_attachments_report", "report_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    attachment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("citizen_reports.report_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )


class CitizenReportStatusHistory(Base):
    """Audit trail of status transitions for a citizen road complaint."""

    __tablename__ = "citizen_report_status_history"
    __table_args__ = (
        Index("ix_citizen_report_history_report", "report_id"),
        Index("ix_citizen_report_history_changed_at", "changed_at"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    history_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("citizen_reports.report_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    previous_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    changed_by_type: Mapped[str] = mapped_column(String(16), nullable=False)
    changed_by_id: Mapped[str] = mapped_column(String(64), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class CitizenReportComment(Base):
    """Communication thread between citizens and authorized staff on a complaint."""

    __tablename__ = "citizen_report_comments"
    __table_args__ = (
        Index("ix_citizen_report_comments_report", "report_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    comment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("citizen_reports.report_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    author_type: Mapped[str] = mapped_column(String(16), nullable=False)
    author_id: Mapped[str] = mapped_column(String(64), nullable=False)
    author_name: Mapped[str] = mapped_column(String(120), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )


class CitizenNotification(Base):
    """In-app notification records for registered citizens."""

    __tablename__ = "citizen_notifications"
    __table_args__ = (
        Index("ix_citizen_notifications_citizen_read", "citizen_id", "is_read", "created_at"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    notification_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    citizen_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("citizens.citizen_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    report_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("citizen_reports.report_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=True,
    )
    notification_type: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    action_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utc_now, server_default=func.now()
    )
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, default=None)

    citizen: Mapped["Citizen"] = relationship(back_populates="notifications")
