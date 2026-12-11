"""
Civil Engineer management & account creation service (no Flask objects).

Enforces:
- Strictly Primary Administrator authorization for engineer creation.
- Automatic department, state, and district inheritance from the authenticated session's department.
- Atomic, concurrency-safe per-department sequence numbering that never resets across years.
- Exact Engineer ID format: {YY}{STATE_CODE}CER{SEQUENCE}{DISTRICT_CODE}{DDMM}.
- Cryptographically random temporary password generation; only salted scrypt hash persisted.
"""

import logging
import uuid
from datetime import datetime
from typing import Callable, Dict, List, Optional

from sqlalchemy import inspect as sa_inspect, select
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError

from ..database import Database
from ..models import ROLE_PRIMARY_ADMIN, Administrator, CivilEngineer, Department, Engineer
from ..utils.security import generate_temporary_password, hash_password
from ..utils.validators import ENGINEER_OTHER_QUALIFICATION, validate_engineer_payload
from .id_generation_service import (
    IST,
    IdGenerationError,
    build_engineer_id,
    next_engineer_sequence,
)

logger = logging.getLogger("srams.engineers")

MAX_TRANSACTION_ATTEMPTS = 5
MAX_ID_COLLISION_SKIPS = 50
TEMP_PASSWORD_LENGTH = 12


class EngineerError(Exception):
    """Base user-safe service exception carrying HTTP status and safe message."""

    status = 500
    code = "ENGINEER_OPERATION_FAILED"
    message = "Unable to process engineer request right now. Please try again."

    def __init__(self, message: Optional[str] = None, fields: Optional[Dict[str, str]] = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.fields = fields or {}


class EngineerValidationError(EngineerError):
    status = 400
    code = "VALIDATION_ERROR"
    message = "Please correct the highlighted fields and try again."


class EngineerUnauthorizedError(EngineerError):
    status = 401
    code = "UNAUTHORIZED"
    message = "Your session has expired. Please sign in again."


class EngineerForbiddenError(EngineerError):
    status = 403
    code = "FORBIDDEN"
    message = "You are not authorized to perform this action."


class DuplicateEngineerError(EngineerError):
    status = 409
    code = "DUPLICATE_ENGINEER"
    message = "An account with these details may already exist."


class EngineerServiceUnavailableError(EngineerError):
    status = 503
    code = "SERVICE_UNAVAILABLE"
    message = "Unable to create the account right now. Please try again."


def _is_primary_admin_context(auth_user: Optional[Dict[str, object]]) -> bool:
    if not isinstance(auth_user, dict):
        return False
    return (
        auth_user.get("role") == ROLE_PRIMARY_ADMIN
        and auth_user.get("admin_number") == 1
        and bool(auth_user.get("department_id"))
        and bool(auth_user.get("administration_id"))
    )


class EngineerService:
    def __init__(
        self,
        database: Database,
        password_hash_method: str = "scrypt",
        clock: Optional[Callable[[], datetime]] = None,
    ):
        self._db = database
        self._hash_method = password_hash_method
        self._clock = clock or (lambda: datetime.now(IST))

    def _now_ist(self) -> datetime:
        moment = self._clock()
        if moment.tzinfo is None:
            return moment.replace(tzinfo=IST)
        return moment.astimezone(IST)

    # ------------------------------------------------------------------ listing
    def list_department_engineers(self, auth_user: Dict[str, object]) -> List[Dict[str, object]]:
        if not self._db.is_configured:
            logger.error("Engineer listing attempted while database is not configured")
            raise EngineerServiceUnavailableError()

        dept_id = auth_user.get("department_id") if isinstance(auth_user, dict) else None
        if not dept_id or not isinstance(dept_id, str):
            raise EngineerUnauthorizedError()

        try:
            with self._db.session() as session:
                rows = session.scalars(
                    select(Engineer)
                    .where(Engineer.department_id == dept_id)
                    .order_by(Engineer.department_sequence.desc())
                ).all()
                return [self._serialize_engineer(row) for row in rows]
        except SQLAlchemyError:
            logger.exception("Database error while listing department engineers")
            raise EngineerServiceUnavailableError(
                "Unable to load engineers right now. Please try again."
            )

    def create_engineer(self, auth_user: Dict[str, object], payload) -> Dict[str, object]:
        if not self._db.is_configured:
            logger.error("Engineer creation attempted while database is not configured")
            raise EngineerServiceUnavailableError()

        if not isinstance(auth_user, dict) or not auth_user.get("department_id"):
            raise EngineerUnauthorizedError()

        if not _is_primary_admin_context(auth_user):
            logger.warning(
                "Primary Administrator authorization denied (admin=%s, role=%s, department=%s)",
                auth_user.get("administration_id"),
                auth_user.get("role"),
                auth_user.get("department_id"),
            )
            raise EngineerForbiddenError()

        logger.info(
            "Primary Administrator authorization passed (admin=%s, department=%s)",
            auth_user.get("administration_id"),
            auth_user.get("department_id"),
        )

        now_ist = self._now_ist()
        clean, field_errors = validate_engineer_payload(payload, today=now_ist.date())
        if field_errors:
            logger.warning(
                "Engineer registration validation failed (department=%s, fields=%s)",
                auth_user.get("department_id"),
                sorted(field_errors.keys()),
            )
            raise EngineerValidationError(fields=field_errors)

        # Generate and hash temporary password outside DB transaction so scrypt work
        # never holds row locks. Never log plaintext password or password hash.
        temporary_password = generate_temporary_password(TEMP_PASSWORD_LENGTH)
        password_hash = hash_password(temporary_password, self._hash_method)
        logger.info(
            "Temporary password generated and hashed with %s for department %s",
            self._hash_method,
            auth_user.get("department_id"),
        )

        dept_id = str(auth_user["department_id"])
        admin_id = str(auth_user["administration_id"])

        last_error: Optional[Exception] = None
        for attempt in range(1, MAX_TRANSACTION_ATTEMPTS + 1):
            try:
                return self._create_in_transaction(
                    dept_id=dept_id,
                    admin_id=admin_id,
                    clean=clean,
                    password_hash=password_hash,
                    temporary_password=temporary_password,
                    now_ist=now_ist,
                )
            except (EngineerForbiddenError, EngineerUnauthorizedError, DuplicateEngineerError):
                raise
            except IdGenerationError:
                logger.exception("Failed to generate Engineer ID for department %s", dept_id)
                raise EngineerServiceUnavailableError()
            except IntegrityError as exc:
                last_error = exc
                self._raise_if_duplicate_email(str(clean["email"]))
                logger.exception(
                    "Integrity conflict during engineer creation (attempt %s, department=%s)",
                    attempt,
                    dept_id,
                )
            except OperationalError as exc:
                last_error = exc
                logger.exception(
                    "Transient database error during engineer creation (attempt %s, department=%s)",
                    attempt,
                    dept_id,
                )
            except SQLAlchemyError as exc:
                last_error = exc
                logger.exception("Database error during engineer creation")
                raise EngineerServiceUnavailableError()

        logger.error(
            "Engineer creation failed after %s attempts: %s", MAX_TRANSACTION_ATTEMPTS, last_error
        )
        raise EngineerServiceUnavailableError()

    def _create_in_transaction(
        self,
        dept_id: str,
        admin_id: str,
        clean: Dict[str, object],
        password_hash: str,
        temporary_password: str,
        now_ist: datetime,
    ) -> Dict[str, object]:
        with self._db.session() as session:
            with session.begin():  # commit on success, rollback on ANY exception
                logger.info(
                    "Database transaction started for engineer creation (department=%s, admin=%s)",
                    dept_id,
                    admin_id,
                )
                # 1. Reserve the department's next sequence FIRST. This write takes the
                #    per-department counter row lock (MySQL) / write lock (SQLite), so
                #    concurrent creations for the same department are serialized and a
                #    rollback on any later failure releases the number again.
                sequence = next_engineer_sequence(session, dept_id)

                # 2. Re-verify the authenticated administrator against the database.
                department = session.scalar(
                    select(Department).where(Department.department_id == dept_id)
                )
                administrator = session.scalar(
                    select(Administrator).where(Administrator.administration_id == admin_id)
                )

                if department is None or administrator is None:
                    logger.warning(
                        "Authenticated department/admin not found in DB (department=%s, admin=%s)",
                        dept_id,
                        admin_id,
                    )
                    raise EngineerUnauthorizedError()

                if administrator.department_id != department.department_id:
                    logger.warning(
                        "Administrator %s does not belong to department %s",
                        admin_id,
                        dept_id,
                    )
                    raise EngineerUnauthorizedError()

                if (department.status or "").upper() != "ACTIVE" or (
                    administrator.status or ""
                ).upper() != "ACTIVE":
                    logger.warning(
                        "Inactive department or administrator blocked engineer creation (department=%s, admin=%s)",
                        dept_id,
                        admin_id,
                    )
                    raise EngineerForbiddenError()

                if (
                    administrator.role != ROLE_PRIMARY_ADMIN
                    or administrator.admin_number != 1
                ):
                    logger.warning(
                        "DB role verification denied non-Primary Admin (admin=%s, role=%s, number=%s)",
                        admin_id,
                        administrator.role,
                        administrator.admin_number,
                    )
                    raise EngineerForbiddenError()

                logger.info(
                    "Department identified for engineer association: %s (%s, %s)",
                    department.department_id,
                    department.district_name,
                    department.state_name,
                )

                # 3. Duplicate account check (UNIQUE constraint remains final guarantee).
                existing_email = session.scalar(
                    select(Engineer.id).where(Engineer.email == clean["email"])
                )
                if existing_email is not None:
                    logger.info(
                        "Duplicate engineer email rejected (department=%s)",
                        department.department_id,
                    )
                    raise DuplicateEngineerError(
                        fields={"email": "An account with this email address may already exist."}
                    )

                # 4. Build the Engineer ID. Two departments in the same district can, in
                #    rare cases, produce an identical ID (same year, sequence and joining
                #    DDMM). The complete ID must be unique, so on such a collision this
                #    department's counter advances to its next number.
                engineer_id = None
                for _ in range(MAX_ID_COLLISION_SKIPS):
                    candidate = build_engineer_id(
                        state_code=department.state_code,
                        district_name=department.district_name,
                        sequence=sequence,
                        joining_date=clean["joining_date"],
                        now=now_ist,
                    )
                    collision = session.scalar(
                        select(Engineer.id).where(Engineer.engineer_id == candidate)
                    )
                    if collision is None:
                        engineer_id = candidate
                        break
                    logger.warning(
                        "Engineer ID %s already in use; advancing sequence for department %s",
                        candidate,
                        dept_id,
                    )
                    sequence = next_engineer_sequence(session, dept_id)
                if engineer_id is None:
                    raise IdGenerationError("Unable to allocate a unique Engineer ID")

                logger.info(
                    "Generated Engineer ID %s (department=%s, sequence=%03d)",
                    engineer_id,
                    department.department_id,
                    sequence,
                )

                is_other = clean["qualification"] == ENGINEER_OTHER_QUALIFICATION
                engineer = Engineer(
                    engineer_id=engineer_id,
                    department_id=department.department_id,
                    department_sequence=sequence,
                    full_name=str(clean["full_name"]),
                    date_of_birth=clean["date_of_birth"],
                    mobile_number=str(clean["mobile_number"]),
                    email=str(clean["email"]),
                    qualification=str(clean["qualification"]),
                    other_qualification=str(clean["other_qualification"]) if is_other else None,
                    joining_date=clean["joining_date"],
                    state_code=department.state_code,
                    state_name=department.state_name,
                    district_id=department.district_id,
                    district_name=department.district_name,
                    created_by_admin_id=administrator.administration_id,
                    password_hash=password_hash,
                    status="ACTIVE",
                )
                session.add(engineer)
                session.flush()
                if sa_inspect(session.get_bind()).has_table("civil_engineers"):
                    existing_ce = session.scalar(
                        select(CivilEngineer.engineer_id).where(
                            (CivilEngineer.engineer_code == engineer_id)
                            | (CivilEngineer.email == str(clean["email"]))
                        )
                    )
                    if existing_ce is None:
                        session.add(
                            CivilEngineer(
                                engineer_id=str(uuid.uuid4()),
                                engineer_code=engineer_id,
                                department_id=department.department_id,
                                full_name=str(clean["full_name"]),
                                email=str(clean["email"]),
                                designation=(
                                    str(clean["other_qualification"])
                                    if is_other
                                    else str(clean["qualification"])
                                )[:100],
                                password_hash=password_hash,
                                assigned_region_ids_json="[]",
                                status="ACTIVE",
                            )
                        )
                        session.flush()
                logger.info(
                    "Inserted engineer record into transaction (engineer_id=%s, department=%s)",
                    engineer_id,
                    department.department_id,
                )

                serialized = self._serialize_engineer(engineer, department_name=department.department_name)

        logger.info(
            "Database transaction committed; created Civil Engineer %s for department %s by Primary Admin %s",
            serialized["engineer_id"],
            dept_id,
            admin_id,
        )
        return {
            "engineer": serialized,
            "temporary_password": temporary_password,
        }

    def _raise_if_duplicate_email(self, email: str) -> None:
        with self._db.session() as session:
            existing = session.scalar(select(Engineer.id).where(Engineer.email == email))
            if existing is not None:
                raise DuplicateEngineerError(
                    fields={"email": "An account with this email address may already exist."}
                )

    @staticmethod
    def _serialize_engineer(
        engineer: Engineer, department_name: Optional[str] = None
    ) -> Dict[str, object]:
        """Safe serialization: never includes password_hash or temporary password."""
        data: Dict[str, object] = {
            "engineer_id": engineer.engineer_id,
            "full_name": engineer.full_name,
            "date_of_birth": engineer.date_of_birth.isoformat() if engineer.date_of_birth else None,
            "mobile_number": engineer.mobile_number,
            "email": engineer.email,
            # Display qualification: the specified text when "Other (Specify)" was chosen.
            "qualification": engineer.other_qualification or engineer.qualification,
            "qualification_option": engineer.qualification,
            "other_qualification": engineer.other_qualification,
            "joining_date": engineer.joining_date.isoformat() if engineer.joining_date else None,
            "department_id": engineer.department_id,
            "state": engineer.state_name,
            "district": engineer.district_name,
        }
        if department_name is not None:
            data["department_name"] = department_name
        return data
