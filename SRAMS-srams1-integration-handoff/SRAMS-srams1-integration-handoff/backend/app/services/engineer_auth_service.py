"""
Civil Engineer authentication & server-side session service (no Flask objects).

Security rules:
- Requires three credentials: Department ID + Engineer ID + Password.
- Verifies Department exists, Engineer exists, and that Engineer belongs to that Department.
- Executes constant-time scrypt verification even on unknown IDs to prevent user enumeration.
- Checks Department and Engineer active status only after valid password verification.
- Creates, verifies, expires, and revokes server-side `EngineerSession` records in MySQL.
- Never stores or logs plaintext passwords or exposes password hashes.
"""

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Optional

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from ..database import Database
from ..models import Department, Engineer, EngineerSession
from ..utils.security import (
    generate_csrf_token,
    generate_session_token,
    hash_session_token,
    verify_password_constant_time,
)

logger = logging.getLogger("srams.engineer_auth")

_ID_FORMAT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_/]{2,31}$")

INVALID_ENGINEER_CREDENTIALS_MSG = "Invalid Department ID, Engineer ID, or Password."


class EngineerAuthError(Exception):
    status = 401
    code = "ENGINEER_AUTH_FAILED"
    message = INVALID_ENGINEER_CREDENTIALS_MSG

    def __init__(self, message: Optional[str] = None, fields: Optional[Dict[str, str]] = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.fields = fields or {}


class EngineerAuthValidationError(EngineerAuthError):
    status = 400
    code = "VALIDATION_ERROR"
    message = "Please enter your Department ID, Engineer ID, and Password."


class InvalidEngineerCredentialsError(EngineerAuthError):
    status = 401
    code = "INVALID_CREDENTIALS"
    message = INVALID_ENGINEER_CREDENTIALS_MSG


class EngineerAccountInactiveError(EngineerAuthError):
    status = 403
    code = "ACCOUNT_INACTIVE"
    message = "This account is currently inactive. Please contact your department administrator."


class EngineerUnauthenticatedError(EngineerAuthError):
    status = 401
    code = "UNAUTHORIZED"
    message = "Authentication required."


class EngineerAuthServiceUnavailableError(EngineerAuthError):
    status = 503
    code = "SERVICE_UNAVAILABLE"
    message = "Unable to log in right now. Please try again."


def _to_utc_naive(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment
    return moment.astimezone(timezone.utc).replace(tzinfo=None)


def _format_utc_iso(naive_utc: datetime) -> str:
    return naive_utc.replace(tzinfo=timezone.utc).isoformat()


def validate_engineer_login_payload(payload) -> tuple:
    if not isinstance(payload, dict):
        return {}, {"_form": "Invalid login request."}

    errors: Dict[str, str] = {}
    raw_dept = payload.get("department_id")
    raw_eng = payload.get("engineer_id")
    raw_password = payload.get("password")

    dept_id = raw_dept.strip().upper() if isinstance(raw_dept, str) else ""
    eng_id = raw_eng.strip().upper() if isinstance(raw_eng, str) else ""
    password = raw_password if isinstance(raw_password, str) else ""

    if not dept_id:
        errors["department_id"] = "Department ID is required."
    elif not _ID_FORMAT.match(dept_id):
        errors["department_id"] = "Enter a valid alphanumeric Department ID."

    if not eng_id:
        errors["engineer_id"] = "Engineer ID is required."
    elif not _ID_FORMAT.match(eng_id):
        errors["engineer_id"] = "Enter a valid alphanumeric Engineer ID."

    if not password:
        errors["password"] = "Password is required."
    elif len(password) > 128:
        errors["password"] = "Invalid password length."

    return {
        "department_id": dept_id,
        "engineer_id": eng_id,
        "password": password,
    }, errors


class EngineerAuthService:
    def __init__(
        self,
        database: Database,
        session_ttl_seconds: int = 28800,
        clock: Optional[Callable[[], datetime]] = None,
    ):
        self._db = database
        self._ttl_seconds = max(60, int(session_ttl_seconds))
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def _now_utc_naive(self) -> datetime:
        return _to_utc_naive(self._clock())

    def authenticate(
        self, payload, prior_session_token: Optional[str] = None
    ) -> Dict[str, object]:
        if not self._db.is_configured:
            logger.error("Engineer login attempted while database is not configured")
            raise EngineerAuthServiceUnavailableError()

        clean, field_errors = validate_engineer_login_payload(payload)
        if field_errors:
            raise EngineerAuthValidationError(fields=field_errors)

        dept_id = clean["department_id"]
        eng_id = clean["engineer_id"]
        password = clean["password"]
        clean["password"] = ""

        try:
            with self._db.session() as session:
                department = session.scalar(
                    select(Department).where(Department.department_id == dept_id)
                )
                # Verify all three credentials against the same engineer + department relation.
                engineer = session.scalar(
                    select(Engineer).where(
                        Engineer.engineer_id == eng_id,
                        Engineer.department_id == dept_id,
                    )
                )

                # Constant-time scrypt check regardless of whether engineer/dept matched
                stored_hash = engineer.password_hash if engineer is not None else None
                password_ok = verify_password_constant_time(stored_hash, password)

                belongs_to_dept = (
                    department is not None
                    and engineer is not None
                    and engineer.department_id == department.department_id
                )

                if not (belongs_to_dept and password_ok):
                    logger.warning(
                        "Failed Civil Engineer login attempt (department=%s, engineer=%s)",
                        dept_id,
                        eng_id,
                    )
                    raise InvalidEngineerCredentialsError()

                if (department.status or "").upper() != "ACTIVE":
                    raise EngineerAccountInactiveError(
                        "Your department account is currently inactive. Please contact system administration."
                    )

                if (engineer.status or "").upper() != "ACTIVE":
                    raise EngineerAccountInactiveError()

                now_utc = self._now_utc_naive()
                expires_utc = now_utc + timedelta(seconds=self._ttl_seconds)

                if prior_session_token:
                    prior_hash = hash_session_token(prior_session_token)
                    old_row = session.scalar(
                        select(EngineerSession).where(
                            EngineerSession.session_token_hash == prior_hash
                        )
                    )
                    if old_row is not None and old_row.revoked_at is None:
                        old_row.revoked_at = now_utc

                raw_token = generate_session_token()
                csrf_token = generate_csrf_token()
                new_session = EngineerSession(
                    session_token_hash=hash_session_token(raw_token),
                    csrf_token=csrf_token,
                    department_id=department.department_id,
                    engineer_id=engineer.engineer_id,
                    created_at=now_utc,
                    expires_at=expires_utc,
                    revoked_at=None,
                )
                session.add(new_session)
                session.commit()

                engineer_info = self._serialize_engineer_details(department, engineer)
        except EngineerAuthError:
            raise
        except SQLAlchemyError:
            logger.exception("Database error during Civil Engineer login")
            raise EngineerAuthServiceUnavailableError()

        logger.info(
            "Authenticated Civil Engineer %s for department %s",
            engineer_info["engineer_id"],
            engineer_info["department_id"],
        )
        return {
            "raw_session_token": raw_token,
            "csrf_token": csrf_token,
            "expires_at": _format_utc_iso(expires_utc),
            "engineer": engineer_info,
        }

    def verify_session(self, raw_session_token: Optional[str]) -> Dict[str, object]:
        if not raw_session_token or not isinstance(raw_session_token, str):
            raise EngineerUnauthenticatedError()
        if not self._db.is_configured:
            raise EngineerAuthServiceUnavailableError(
                "Unable to verify session right now. Please try again."
            )

        token_hash = hash_session_token(raw_session_token)
        now_utc = self._now_utc_naive()

        try:
            with self._db.session() as session:
                row = session.execute(
                    select(EngineerSession, Department, Engineer)
                    .join(Department, EngineerSession.department_id == Department.department_id)
                    .join(Engineer, EngineerSession.engineer_id == Engineer.engineer_id)
                    .where(EngineerSession.session_token_hash == token_hash)
                ).first()

                if row is None:
                    raise EngineerUnauthenticatedError()

                sess_record, department, engineer = row

                if sess_record.revoked_at is not None:
                    raise EngineerUnauthenticatedError()

                if sess_record.expires_at <= now_utc:
                    sess_record.revoked_at = now_utc
                    session.commit()
                    raise EngineerUnauthenticatedError(
                        "Your session has expired. Please log in again."
                    )

                if engineer.department_id != department.department_id:
                    sess_record.revoked_at = now_utc
                    session.commit()
                    raise EngineerUnauthenticatedError()

                if (department.status or "").upper() != "ACTIVE":
                    sess_record.revoked_at = now_utc
                    session.commit()
                    raise EngineerAccountInactiveError(
                        "Your department account is currently inactive. Please contact system administration."
                    )

                if (engineer.status or "").upper() != "ACTIVE":
                    sess_record.revoked_at = now_utc
                    session.commit()
                    raise EngineerAccountInactiveError()

                return {
                    "csrf_token": sess_record.csrf_token,
                    "expires_at": _format_utc_iso(sess_record.expires_at),
                    "engineer": self._serialize_engineer_details(department, engineer),
                }
        except EngineerAuthError:
            raise
        except SQLAlchemyError:
            logger.exception("Database error while verifying Civil Engineer session")
            raise EngineerAuthServiceUnavailableError(
                "Unable to verify session right now. Please try again."
            )

    def revoke_session(self, raw_session_token: Optional[str]) -> None:
        if not raw_session_token or not isinstance(raw_session_token, str):
            return
        if not self._db.is_configured:
            return

        token_hash = hash_session_token(raw_session_token)
        now_utc = self._now_utc_naive()
        try:
            with self._db.session() as session:
                sess_record = session.scalar(
                    select(EngineerSession).where(
                        EngineerSession.session_token_hash == token_hash
                    )
                )
                if sess_record is not None and sess_record.revoked_at is None:
                    sess_record.revoked_at = now_utc
                    session.commit()
        except SQLAlchemyError:
            logger.exception("Database error while revoking Civil Engineer session")

    @staticmethod
    def _serialize_engineer_details(
        department: Department, engineer: Engineer
    ) -> Dict[str, object]:
        """
        Permitted Personal & Professional metadata from MySQL.
        Never exposes password, password_hash, internal PKs, or admin metadata.
        """
        qualification = engineer.other_qualification or engineer.qualification
        return {
            "full_name": engineer.full_name,
            "engineer_id": engineer.engineer_id,
            "date_of_birth": (
                engineer.date_of_birth.isoformat() if engineer.date_of_birth else None
            ),
            "mobile_number": engineer.mobile_number,
            "email": engineer.email,
            "department_name": department.department_name,
            "department_id": department.department_id,
            "state": engineer.state_name or department.state_name,
            "district": engineer.district_name or department.district_name,
            "designation": "Civil Engineer",
            "qualification": qualification,
            "joining_date": (
                engineer.joining_date.isoformat() if engineer.joining_date else None
            ),
        }
