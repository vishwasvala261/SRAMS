"""Department model."""

from datetime import datetime
from typing import List

from sqlalchemy import DateTime, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("department_id", name="uq_departments_department_id"),
        UniqueConstraint("official_email", name="uq_departments_official_email"),
        # The same body cannot register two departments with the same (normalised) name.
        UniqueConstraint(
            "governing_body_id", "department_name_key", name="uq_departments_body_name"
        ),
        # A municipal body can only be registered once per state, district, and body type.
        UniqueConstraint(
            "state_code",
            "district_id",
            "governing_body_type",
            "governing_body_name_key",
            name="uq_departments_municipal_body",
        ),
        Index("ix_departments_state_district", "state_code", "district_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    department_id: Mapped[str] = mapped_column(String(32), nullable=False)
    department_name: Mapped[str] = mapped_column(String(150), nullable=False)
    department_name_key: Mapped[str] = mapped_column(String(150), nullable=False)
    department_head: Mapped[str] = mapped_column(String(100), nullable=False)
    official_email: Mapped[str] = mapped_column(String(254), nullable=False)
    contact_number: Mapped[str] = mapped_column(String(20), nullable=False)

    state_code: Mapped[str] = mapped_column(String(8), nullable=False)
    state_name: Mapped[str] = mapped_column(String(100), nullable=False)
    district_id: Mapped[str] = mapped_column(String(16), nullable=False)
    district_name: Mapped[str] = mapped_column(String(100), nullable=False)
    governing_body_id: Mapped[str] = mapped_column(String(32), nullable=False)
    governing_body_name: Mapped[str] = mapped_column(String(200), nullable=False)
    governing_body_name_key: Mapped[str] = mapped_column(String(200), nullable=False)
    governing_body_type: Mapped[str] = mapped_column(String(40), nullable=False)

    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    administrators: Mapped[List["Administrator"]] = relationship(  # noqa: F821
        back_populates="department",
        primaryjoin="Department.department_id == Administrator.department_id",
        order_by="Administrator.admin_number",
        cascade="all, delete-orphan",
    )
    engineers: Mapped[List["Engineer"]] = relationship(  # noqa: F821
        back_populates="department",
        primaryjoin="Department.department_id == Engineer.department_id",
        order_by="Engineer.department_sequence",
    )


class DepartmentIdCounter(Base):
    """
    Per-prefix serial counter, keyed by the 8-char `{STATE}{CITY}{DDMM}` prefix.

    The key has no year, and rows are never reset or deleted, so a serial can never
    be reused for the same prefix across years. Incremented inside the registration
    transaction (row-locked), so a rollback also rolls the serial back.
    """

    __tablename__ = "department_id_counters"
    __table_args__ = ({"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},)

    prefix: Mapped[str] = mapped_column(String(16), primary_key=True)
    last_serial: Mapped[int] = mapped_column(nullable=False, default=0)
