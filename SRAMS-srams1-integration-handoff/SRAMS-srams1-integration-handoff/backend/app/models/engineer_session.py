"""Server-side authenticated Civil Engineer session model."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class EngineerSession(Base):
    """
    Server-side session store backing HTTP-only Civil Engineer session cookies.

    Only the SHA-256 hash of the session token is persisted; the raw token resides
    solely in the signed HTTP-only browser cookie. Separate from `admin_sessions`
    so engineer and administrator sessions never collide or interfere.
    """

    __tablename__ = "engineer_sessions"
    __table_args__ = (
        UniqueConstraint("session_token_hash", name="uq_engineer_sessions_token_hash"),
        Index("ix_engineer_sessions_engineer_id", "engineer_id"),
        Index("ix_engineer_sessions_expires_at", "expires_at"),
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
    engineer_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("engineers.engineer_id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, default=None)
