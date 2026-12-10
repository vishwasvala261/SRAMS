"""Administrator model: four accounts per department (no per-admin password)."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

ROLE_PRIMARY_ADMIN = "Primary Admin"
ROLE_ADMIN = "Admin"


class Administrator(Base):
    __tablename__ = "administrators"
    __table_args__ = (
        UniqueConstraint("administration_id", name="uq_administrators_administration_id"),
        UniqueConstraint("department_id", "admin_number", name="uq_administrators_dept_number"),
        CheckConstraint("admin_number BETWEEN 1 AND 4", name="ck_administrators_number"),
        Index("ix_administrators_department_id", "department_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    administration_id: Mapped[str] = mapped_column(String(32), nullable=False)
    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    admin_number: Mapped[int] = mapped_column(nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    department: Mapped["Department"] = relationship(
        back_populates="administrators",
        primaryjoin="Administrator.department_id == Department.department_id",
    )  # noqa: F821
