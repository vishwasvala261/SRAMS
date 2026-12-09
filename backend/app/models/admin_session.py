"""Server-side authenticated administration session model."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class AdminSession(Base):
    """
    Server-side session store backing HTTP-only session cookies.

    Only the SHA-256 hash of the session token is persisted; the raw token resides
    solely in the signed HTTP-only browser cookie. Revoking or expiring a row here
    immediately invalidates access across all protected endpoints.
    """

    __tablename__ = "admin_sessions"
    __table_args__ = (
        UniqueConstraint("session_token_hash", name="uq_admin_sessions_token_hash"),
        Index("ix_admin_sessions_admin_id", "administration_id"),
        Index("ix_admin_sessions_expires_at", "expires_at"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    administration_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("administrators.administration_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, default=None)
