"""Civil Engineer model associated with a registered department."""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class Engineer(Base):
    __tablename__ = "engineers"
    __table_args__ = (
        UniqueConstraint("engineer_id", name="uq_engineers_engineer_id"),
        UniqueConstraint("email", name="uq_engineers_email"),
        UniqueConstraint(
            "department_id", "department_sequence", name="uq_engineers_dept_sequence"
        ),
        CheckConstraint("department_sequence >= 1", name="ck_engineers_dept_sequence"),
        Index("ix_engineers_department_id", "department_id"),
        {"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    engineer_id: Mapped[str] = mapped_column(String(32), nullable=False)
    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    department_sequence: Mapped[int] = mapped_column(nullable=False)

    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    qualification: Mapped[str] = mapped_column(String(150), nullable=False)
    other_qualification: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    joining_date: Mapped[date] = mapped_column(Date, nullable=False)

    state_code: Mapped[str] = mapped_column(String(8), nullable=False)
    state_name: Mapped[str] = mapped_column(String(100), nullable=False)
    district_id: Mapped[str] = mapped_column(String(16), nullable=False)
    district_name: Mapped[str] = mapped_column(String(100), nullable=False)

    created_by_admin_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("administrators.administration_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    department: Mapped["Department"] = relationship(  # noqa: F821
        back_populates="engineers",
        primaryjoin="Engineer.department_id == Department.department_id",
    )


class EngineerSequenceCounter(Base):
    """
    Per-department Civil Engineer creation counter.

    Keyed only by department (no year), never reset or deleted, so numbering continues
    across calendar years. Incremented inside the engineer-creation transaction with a
    row lock, so concurrent requests queue and a rollback releases the number.
    """

    __tablename__ = "engineer_sequence_counters"
    __table_args__ = ({"mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},)

    department_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("departments.department_id", ondelete="RESTRICT", onupdate="CASCADE"),
        primary_key=True,
    )
    last_sequence: Mapped[int] = mapped_column(nullable=False, default=0)
