"""
Department registration business logic (no Flask objects in here).

Flow: validate -> verify jurisdiction against the government directory -> hash password
-> ONE database transaction { duplicate check, reserve Department ID, insert department,
insert 4 administrators } -> commit. Any failure rolls the whole transaction back, so a
returned success always corresponds to committed rows.
"""

import logging
from datetime import datetime
from typing import Callable, Dict, List, Optional

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError, OperationalError

from ..database import Database
from ..models import ROLE_ADMIN, ROLE_PRIMARY_ADMIN, Administrator, Department
from ..utils.security import generate_unique_administration_ids, hash_password
from ..utils.validators import normalize_name_key, validate_registration_payload
from .directory_service import SUPPORTED_GOVERNING_BODY_TYPES
from .id_generation_service import (
    IST,
    IdGenerationError,
    build_prefix,
    canonical_city_name,
    next_department_id,
)

logger = logging.getLogger("srams.registration")

ADMIN_ACCOUNTS_PER_DEPARTMENT = 4
MAX_TRANSACTION_ATTEMPTS = 3
DUPLICATE_MUNICIPAL_BODY_MESSAGE = (
    "This municipal body is already registered with SRAMS. "
    "Please contact the existing registered department if you require assistance."
)


class RegistrationError(Exception):
    """Base class: carries an HTTP status and a safe, user-facing message."""

    status = 500
    code = "REGISTRATION_FAILED"
    message = "Unable to complete registration. Please try again."

    def __init__(self, message: Optional[str] = None, fields: Optional[Dict[str, str]] = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.fields = fields or {}


class ValidationFailed(RegistrationError):
    status = 400
    code = "VALIDATION_ERROR"
    message = "Please correct the highlighted fields and try again."


class JurisdictionNotVerified(RegistrationError):
    status = 422
    code = "JURISDICTION_NOT_VERIFIED"
    message = "The provided information could not be verified."


class DuplicateDepartment(RegistrationError):
    status = 409
    code = "DUPLICATE_DEPARTMENT"
    message = "This department may already be registered."


class RegistrationUnavailable(RegistrationError):
    status = 503
    code = "SERVICE_UNAVAILABLE"
    message = "Unable to complete registration. Please try again."


_BODY_TYPE_LABELS = {t["code"]: t["name"] for t in SUPPORTED_GOVERNING_BODY_TYPES}


class RegistrationService:
    def __init__(
        self,
        database: Database,
        directory_service,
        password_hash_method: str = "scrypt",
        clock: Optional[Callable[[], datetime]] = None,
    ):
        self._db = database
        self._directory = directory_service
        self._hash_method = password_hash_method
        self._clock = clock or (lambda: datetime.now(IST))

    # ------------------------------------------------------------------ public API
    def register(self, payload) -> Dict[str, object]:
        if not self._db.is_configured:
            logger.error("Registration attempted but the database is not configured")
            raise RegistrationUnavailable()

        values, field_errors = validate_registration_payload(payload)
        if field_errors:
            raise ValidationFailed(fields=field_errors)

        jurisdiction = self._verify_jurisdiction(values)

        # Hash BEFORE opening the transaction so slow hashing never holds database locks.
        password_hash = hash_password(values["password"], self._hash_method)
        values["password"] = ""  # drop plaintext as early as possible

        prefix = self._department_prefix(jurisdiction)

        last_error: Optional[Exception] = None
        for attempt in range(1, MAX_TRANSACTION_ATTEMPTS + 1):
            try:
                return self._register_in_transaction(values, jurisdiction, password_hash, prefix)
            except DuplicateDepartment:
                raise
            except IntegrityError as exc:
                # Either a concurrent duplicate or a (very unlikely) ID collision.
                last_error = exc
                self._raise_if_duplicate(values, jurisdiction)
                logger.warning("Integrity conflict during registration (attempt %s)", attempt)
            except OperationalError as exc:
                last_error = exc  # deadlock / lock wait / dropped connection
                logger.warning("Transient database error during registration (attempt %s): %s", attempt, exc.orig)

        logger.error("Registration failed after %s attempts: %s", MAX_TRANSACTION_ATTEMPTS, last_error)
        raise RegistrationUnavailable()

    # ------------------------------------------------------------ jurisdiction check
    def _verify_jurisdiction(self, values: Dict[str, str]) -> Dict[str, str]:
        """Re-check the submitted codes against the directory; names come from the directory."""
        try:
            states = self._directory.get_states()
            state = self._find(states, values["state_id"])

            districts = self._directory.get_districts(values["state_id"]) if state else None
            district = self._find(districts, values["district_id"]) if districts else None

            body_type = values["governing_body_type"].upper()
            if body_type not in _BODY_TYPE_LABELS:
                raise JurisdictionNotVerified(fields={"governing_body_type": "Invalid category."})

            bodies = (
                self._directory.get_governing_bodies(
                    values["district_id"], body_type, state_id=values["state_id"]
                )
                if district
                else None
            )
            body = self._find(bodies, values["governing_body_id"]) if bodies else None
        except RegistrationError:
            raise
        except Exception:
            logger.exception("Directory lookup failed during registration")
            raise RegistrationUnavailable()

        for result in (states, districts, bodies):
            # Offline fallback data is never accepted as proof of an official jurisdiction.
            if result and result.get("meta", {}).get("source") == "fallback":
                logger.warning("Rejecting registration: directory served fallback data")
                raise JurisdictionNotVerified()

        if not (state and district and body):
            raise JurisdictionNotVerified()

        return {
            "state_code": values["state_id"],
            "state_name": state["name"],
            "district_id": district["code"],
            "district_name": district["name"],
            "governing_body_id": body["code"],
            "governing_body_name": body["name"],
            "governing_body_type": body_type,
        }

    @staticmethod
    def _find(result, code: str):
        if not result:
            return None
        for item in result.get("items", []):
            if str(item.get("code")) == str(code):
                return item
        return None

    def _department_prefix(self, jurisdiction: Dict[str, str]) -> str:
        city = canonical_city_name(
            jurisdiction["governing_body_name"], jurisdiction["district_name"]
        )
        try:
            return build_prefix(jurisdiction["state_code"], city, self._clock())
        except IdGenerationError:
            logger.exception("Department ID prefix could not be built")
            raise JurisdictionNotVerified()

    # ------------------------------------------------------------------ transaction
    def _register_in_transaction(self, values, jurisdiction, password_hash, prefix):
        with self._db.session() as session:
            with session.begin():  # commit on success, rollback on ANY exception
                self._raise_if_duplicate(values, jurisdiction, session=session)

                department_id = next_department_id(session, prefix)
                department = Department(
                    department_id=department_id,
                    department_name=values["department_name"],
                    department_name_key=normalize_name_key(values["department_name"]),
                    department_head=values["department_head"],
                    official_email=values["official_email"],
                    contact_number=values["contact_number"],
                    state_code=jurisdiction["state_code"],
                    state_name=jurisdiction["state_name"],
                    district_id=jurisdiction["district_id"],
                    district_name=jurisdiction["district_name"],
                    governing_body_id=jurisdiction["governing_body_id"],
                    governing_body_name=jurisdiction["governing_body_name"],
                    governing_body_name_key=normalize_name_key(jurisdiction["governing_body_name"]),
                    governing_body_type=jurisdiction["governing_body_type"],
                    password_hash=password_hash,
                    status="ACTIVE",
                )
                session.add(department)
                session.flush()  # assigns department.id for the foreign key

                administrators = self._create_administrators(session, department)

            # Reached only after COMMIT succeeded.
            logger.info("Registered department %s", department.department_id)
            return self._build_result(department, administrators)

    def _create_administrators(self, session, department: Department) -> List[Administrator]:
        # Random IDs: check candidates against existing rows and regenerate on a clash.
        # The UNIQUE constraint on administration_id remains the final guarantee.
        taken: set = set()
        for _ in range(5):
            ids = generate_unique_administration_ids(ADMIN_ACCOUNTS_PER_DEPARTMENT, taken)
            clashes = set(
                session.execute(
                    select(Administrator.administration_id).where(
                        Administrator.administration_id.in_(ids)
                    )
                ).scalars()
            )
            if not clashes:
                break
            taken |= clashes
        else:
            raise RegistrationUnavailable()

        admins: List[Administrator] = []
        for number, administration_id in enumerate(ids, start=1):
            admin = Administrator(
                administration_id=administration_id,
                department_id=department.department_id,
                admin_number=number,
                role=ROLE_PRIMARY_ADMIN if number == 1 else ROLE_ADMIN,
                status="ACTIVE",
            )
            session.add(admin)
            admins.append(admin)
        session.flush()
        return admins

    # -------------------------------------------------------------------- helpers
    def is_municipal_body_registered(
        self,
        state_id: str,
        district_id: str,
        governing_body_type: str,
        governing_body_name: str,
    ) -> bool:
        if not self._db.is_configured:
            return False
        state_code = (state_id or "").strip().upper()
        district_code = (district_id or "").strip()
        body_type = (governing_body_type or "").strip().upper()
        body_name_key = normalize_name_key(governing_body_name or "")
        if not (state_code and district_code and body_type and body_name_key):
            return False

        with self._db.session() as session:
            existing = session.execute(
                select(Department.id).where(
                    (Department.state_code == state_code)
                    & (Department.district_id == district_code)
                    & (Department.governing_body_type == body_type)
                    & (Department.governing_body_name_key == body_name_key)
                ).limit(1)
            ).scalar_one_or_none()
            return existing is not None

    def _raise_if_duplicate(self, values, jurisdiction, session=None) -> None:
        body_name_key = normalize_name_key(jurisdiction["governing_body_name"])
        dept_name_key = normalize_name_key(values["department_name"])

        def check(sess):
            rows = sess.execute(
                select(
                    Department.official_email,
                    Department.state_code,
                    Department.district_id,
                    Department.governing_body_type,
                    Department.governing_body_name_key,
                ).where(
                    or_(
                        Department.official_email == values["official_email"],
                        (
                            (Department.state_code == jurisdiction["state_code"])
                            & (Department.district_id == jurisdiction["district_id"])
                            & (Department.governing_body_type == jurisdiction["governing_body_type"])
                            & (Department.governing_body_name_key == body_name_key)
                        ),
                        (Department.governing_body_id == jurisdiction["governing_body_id"])
                        & (Department.department_name_key == dept_name_key),
                    )
                )
            ).all()
            for email, s_code, d_id, b_type, b_key in rows:
                if email == values["official_email"]:
                    raise DuplicateDepartment(
                        "A department is already registered with this official email address.",
                        fields={"official_email": "This email address is already registered."},
                    )
                if (
                    s_code == jurisdiction["state_code"]
                    and d_id == jurisdiction["district_id"]
                    and b_type == jurisdiction["governing_body_type"]
                    and b_key == body_name_key
                ):
                    raise DuplicateDepartment(
                        DUPLICATE_MUNICIPAL_BODY_MESSAGE,
                        fields={"governing_body_id": DUPLICATE_MUNICIPAL_BODY_MESSAGE},
                    )
            if rows:
                raise DuplicateDepartment(
                    "This department may already be registered for the selected governing body.",
                    fields={"department_name": "This department may already be registered."},
                )

        if session is not None:
            check(session)
        else:
            with self._db.session() as fresh:
                check(fresh)

    @staticmethod
    def _build_result(department: Department, administrators: List[Administrator]) -> Dict[str, object]:
        # Deliberately excludes the password and password hash.
        return {
            "department": {
                "department_id": department.department_id,
                "department_name": department.department_name,
                "state": department.state_name,
                "district": department.district_name,
                "governing_body": department.governing_body_name,
                "governing_body_type": _BODY_TYPE_LABELS.get(
                    department.governing_body_type, department.governing_body_type
                ),
            },
            "administrators": [
                {
                    "administration_id": a.administration_id,
                    "admin_number": a.admin_number,
                    "role": a.role,
                }
                for a in administrators
            ],
        }
