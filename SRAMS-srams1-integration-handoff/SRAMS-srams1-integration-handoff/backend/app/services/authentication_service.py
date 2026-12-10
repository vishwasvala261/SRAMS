"""
Administration authentication & server-side session service (no Flask request/session objects).

Implements Level 4 security rules:
- Requires Department ID + Administration ID + Password.
- Verifies Department exists, Administrator exists, and Administrator belongs to that Department.
- Executes constant-time scrypt verification even on unknown IDs to prevent user enumeration.
- Checks Department and Administrator active status only after valid password verification.
- Creates, verifies, expires, and revokes server-side `AdminSession` records in MySQL.
"""

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Optional

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from ..database import Database
from ..models import AdminSession, Administrator, Department
from ..utils.security import (
    generate_csrf_token,
    generate_session_token,
    hash_session_token,
    verify_password_constant_time,
)
from .directory_service import SUPPORTED_GOVERNING_BODY_TYPES

logger = logging.getLogger("srams.auth")

_ID_FORMAT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_/]{2,31}$")
_BODY_TYPE_LABELS = {t["code"]: t["name"] for t in SUPPORTED_GOVERNING_BODY_TYPES}

INVALID_CREDENTIALS_MSG = "Invalid login credentials. Please check your details and try again."


class AuthError(Exception):
    status = 401
    code = "AUTHENTICATION_FAILED"
    message = INVALID_CREDENTIALS_MSG

    def __init__(self, message: Optional[str] = None, fields: Optional[Dict[str, str]] = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.fields = fields or {}


class AuthValidationError(AuthError):
    status = 400
    code = "VALIDATION_ERROR"
    message = "Please enter your Department ID, Administration ID, and password."


class InvalidCredentialsError(AuthError):
    status = 401
    code = "INVALID_CREDENTIALS"
    message = INVALID_CREDENTIALS_MSG


class AccountInactiveError(AuthError):
    status = 403
    code = "ACCOUNT_INACTIVE"
    message = "This account is currently inactive. Please contact system administration."


class UnauthenticatedError(AuthError):
    status = 401
    code = "UNAUTHORIZED"
    message = "Authentication required."


class AuthServiceUnavailableError(AuthError):
    status = 503
    code = "SERVICE_UNAVAILABLE"
    message = "Unable to complete sign-in right now. Please try again shortly."


def _to_utc_naive(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment
    return moment.astimezone(timezone.utc).replace(tzinfo=None)


def _format_utc_iso(naive_utc: datetime) -> str:
    return naive_utc.replace(tzinfo=timezone.utc).isoformat()


def validate_login_payload(payload) -> tuple:
    if not isinstance(payload, dict):
        return {}, {"_form": "Invalid login request."}

    errors: Dict[str, str] = {}
    raw_dept = payload.get("department_id")
    raw_admin = payload.get("administration_id")
    raw_password = payload.get("password")

    dept_id = raw_dept.strip().upper() if isinstance(raw_dept, str) else ""
    admin_id = raw_admin.strip().upper() if isinstance(raw_admin, str) else ""
    password = raw_password if isinstance(raw_password, str) else ""

    if not dept_id:
        errors["department_id"] = "Department ID is required."
    elif not _ID_FORMAT.match(dept_id):
        errors["department_id"] = "Enter a valid alphanumeric Department ID."

    if not admin_id:
        errors["administration_id"] = "Administration ID is required."
    elif not _ID_FORMAT.match(admin_id):
        errors["administration_id"] = "Enter a valid alphanumeric Administration ID."

    if not password:
        errors["password"] = "Password is required."
    elif len(password) > 128:
        errors["password"] = "Invalid password length."

    return {
        "department_id": dept_id,
        "administration_id": admin_id,
        "password": password,
    }, errors


class AuthenticationService:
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
            logger.error("Login attempted while database is not configured")
            raise AuthServiceUnavailableError()

        clean, field_errors = validate_login_payload(payload)
        if field_errors:
            raise AuthValidationError(fields=field_errors)

        dept_id = clean["department_id"]
        admin_id = clean["administration_id"]
        password = clean["password"]
        clean["password"] = ""

        try:
            with self._db.session() as session:
                department = session.scalar(
                    select(Department).where(Department.department_id == dept_id)
                )
                administrator = session.scalar(
                    select(Administrator).where(Administrator.administration_id == admin_id)
                )

                # Constant-time scrypt execution regardless of whether dept_id exists
                stored_hash = department.password_hash if department is not None else None
                password_ok = verify_password_constant_time(stored_hash, password)

                belongs_to_dept = (
                    department is not None
                    and administrator is not None
                    and administrator.department_id == department.department_id
                )

                if not (belongs_to_dept and password_ok):
                    raise InvalidCredentialsError()

                # Check active account status only after valid credential verification
                if (department.status or "").upper() != "ACTIVE":
                    raise AccountInactiveError(
                        "This department account is currently inactive. Please contact system administration."
                    )

                if (administrator.status or "").upper() != "ACTIVE":
                    raise AccountInactiveError(
                        "This administrator account is currently inactive. Please contact your department head."
                    )

                now_utc = self._now_utc_naive()
                expires_utc = now_utc + timedelta(seconds=self._ttl_seconds)

                # Revoke any prior session token sent by the browser (anti-fixation cleanup)
                if prior_session_token:
                    prior_hash = hash_session_token(prior_session_token)
                    old_row = session.scalar(
                        select(AdminSession).where(
                            AdminSession.session_token_hash == prior_hash
                        )
                    )
                    if old_row is not None and old_row.revoked_at is None:
                        old_row.revoked_at = now_utc

                raw_token = generate_session_token()
                csrf_token = generate_csrf_token()
                new_session = AdminSession(
                    session_token_hash=hash_session_token(raw_token),
                    csrf_token=csrf_token,
                    department_id=department.department_id,
                    administration_id=administrator.administration_id,
                    created_at=now_utc,
                    expires_at=expires_utc,
                    revoked_at=None,
                )
                session.add(new_session)
                session.commit()

                user_info = self._serialize_user(department, administrator)
        except AuthError:
            raise
        except SQLAlchemyError:
            logger.exception("Database error during administration login")
            raise AuthServiceUnavailableError()

        logger.info(
            "Authenticated administrator %s for department %s",
            user_info["administration_id"],
            user_info["department_id"],
        )
        return {
            "raw_session_token": raw_token,
            "csrf_token": csrf_token,
            "expires_at": _format_utc_iso(expires_utc),
            "user": user_info,
        }

    def verify_session(self, raw_session_token: Optional[str]) -> Dict[str, object]:
        if not raw_session_token or not isinstance(raw_session_token, str):
            raise UnauthenticatedError()
        if not self._db.is_configured:
            raise AuthServiceUnavailableError()

        token_hash = hash_session_token(raw_session_token)
        now_utc = self._now_utc_naive()

        try:
            with self._db.session() as session:
                row = session.execute(
                    select(AdminSession, Department, Administrator)
                    .join(Department, AdminSession.department_id == Department.department_id)
                    .join(
                        Administrator,
                        AdminSession.administration_id == Administrator.administration_id,
                    )
                    .where(AdminSession.session_token_hash == token_hash)
                ).first()

                if row is None:
                    raise UnauthenticatedError()

                sess_record, department, administrator = row

                if sess_record.revoked_at is not None:
                    raise UnauthenticatedError()

                if sess_record.expires_at <= now_utc:
                    sess_record.revoked_at = now_utc
                    session.commit()
                    raise UnauthenticatedError("Your session has expired. Please sign in again.")

                if administrator.department_id != department.department_id:
                    sess_record.revoked_at = now_utc
                    session.commit()
                    raise UnauthenticatedError()

                if (department.status or "").upper() != "ACTIVE":
                    sess_record.revoked_at = now_utc
                    session.commit()
                    raise AccountInactiveError(
                        "This department account is currently inactive. Please contact system administration."
                    )

                if (administrator.status or "").upper() != "ACTIVE":
                    sess_record.revoked_at = now_utc
                    session.commit()
                    raise AccountInactiveError(
                        "This administrator account is currently inactive. Please contact your department head."
                    )

                return {
                    "csrf_token": sess_record.csrf_token,
                    "expires_at": _format_utc_iso(sess_record.expires_at),
                    "user": self._serialize_user(department, administrator),
                }
        except AuthError:
            raise
        except SQLAlchemyError:
            logger.exception("Database error while verifying administration session")
            raise AuthServiceUnavailableError()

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
                    select(AdminSession).where(AdminSession.session_token_hash == token_hash)
                )
                if sess_record is not None and sess_record.revoked_at is None:
                    sess_record.revoked_at = now_utc
                    session.commit()
        except SQLAlchemyError:
            logger.exception("Database error while revoking administration session")

    @staticmethod
    def _serialize_user(department: Department, administrator: Administrator) -> Dict[str, object]:
        """Permitted account metadata from MySQL (never includes password or password_hash)."""
        return {
            "department_id": department.department_id,
            "department_name": department.department_name,
            "department_head": department.department_head,
            "official_email": department.official_email,
            "state": department.state_name,
            "district": department.district_name,
            "governing_body": department.governing_body_name,
            "governing_body_type": _BODY_TYPE_LABELS.get(
                department.governing_body_type, department.governing_body_type
            ),
            "administration_id": administrator.administration_id,
            "admin_number": administrator.admin_number,
            "role": administrator.role,
        }
