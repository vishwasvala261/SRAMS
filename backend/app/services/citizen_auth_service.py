"""
Citizen authentication, profile, and server-side session service (no Flask objects).

Security rules:
- Registered citizen accounts only (no OTP, no email verification, no guest submission).
- Passwords hashed with salted scrypt via Werkzeug (`hash_password`).
- Constant-time password verification even when email is not found.
- Disabled accounts (`account_status != 'ACTIVE'`) are blocked from logging in or using sessions.
- Separate server-side `citizen_sessions` table, completely isolated from Admin and Staff sessions.
"""

import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Optional

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from ..database import Database
from ..models import CITIZEN_STATUS_ACTIVE, CITIZEN_STATUS_DISABLED, Citizen, CitizenSession
from ..utils.security import (
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password_constant_time,
)

logger = logging.getLogger("srams.citizen_auth")

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MOBILE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")

INVALID_CITIZEN_CREDENTIALS_MSG = "Invalid email or password."


class CitizenAuthError(Exception):
    status = 401
    code = "CITIZEN_AUTH_FAILED"
    message = INVALID_CITIZEN_CREDENTIALS_MSG

    def __init__(self, message: Optional[str] = None, fields: Optional[Dict[str, str]] = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.fields = fields or {}


class CitizenAuthValidationError(CitizenAuthError):
    status = 400
    code = "VALIDATION_ERROR"
    message = "Please review the highlighted fields and try again."


class CitizenConflictError(CitizenAuthError):
    status = 409
    code = "EMAIL_ALREADY_REGISTERED"
    message = "An account with this email address is already registered."


class InvalidCitizenCredentialsError(CitizenAuthError):
    status = 401
    code = "INVALID_CREDENTIALS"
    message = INVALID_CITIZEN_CREDENTIALS_MSG


class CitizenAccountDisabledError(CitizenAuthError):
    status = 403
    code = "ACCOUNT_DISABLED"
    message = "This citizen account has been disabled and cannot sign in."


class CitizenUnauthenticatedError(CitizenAuthError):
    status = 401
    code = "UNAUTHORIZED"
    message = "Authentication required."


class CitizenAuthServiceUnavailableError(CitizenAuthError):
    status = 503
    code = "SERVICE_UNAVAILABLE"
    message = "Unable to process your request right now. Please try again."


def _to_utc_naive(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment
    return moment.astimezone(timezone.utc).replace(tzinfo=None)


def _format_utc_iso(naive_utc: datetime) -> str:
    return naive_utc.replace(tzinfo=timezone.utc).isoformat()


def _serialize_citizen(citizen: Citizen) -> Dict[str, object]:
    return {
        "citizen_id": citizen.citizen_id,
        "full_name": citizen.full_name,
        "email": citizen.email,
        "mobile_number": citizen.mobile_number,
        "account_status": citizen.account_status,
        "created_at": _format_utc_iso(citizen.created_at) if citizen.created_at else None,
        "updated_at": _format_utc_iso(citizen.updated_at) if citizen.updated_at else None,
    }


def _normalize_mobile(raw: object) -> str:
    return re.sub(r"\s+", " ", str(raw or "").strip())


class CitizenAuthService:
    def __init__(
        self,
        database: Database,
        *,
        session_ttl_seconds: int = 8 * 3600,
        password_hash_method: str = "scrypt",
        clock: Optional[Callable[[], datetime]] = None,
    ):
        self._db = database
        self._ttl_seconds = max(300, int(session_ttl_seconds))
        self._hash_method = password_hash_method
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def _now_utc_naive(self) -> datetime:
        return _to_utc_naive(self._clock())

    def register(self, payload: dict) -> Dict[str, object]:
        if not isinstance(payload, dict):
            raise CitizenAuthValidationError("Invalid registration request.")

        errors: Dict[str, str] = {}
        full_name = str(payload.get("full_name") or "").strip()
        email = str(payload.get("email") or "").strip().lower()
        mobile = _normalize_mobile(payload.get("mobile_number"))
        password = payload.get("password") if isinstance(payload.get("password"), str) else ""

        if len(full_name) < 2 or len(full_name) > 120:
            errors["full_name"] = "Full name must be between 2 and 120 characters."
        if not email or len(email) > 254 or not _EMAIL_RE.match(email):
            errors["email"] = "Enter a valid email address."
        if not mobile or not _MOBILE_RE.match(mobile):
            errors["mobile_number"] = "Enter a valid mobile number (7 to 20 digits/characters)."
        if len(password) < 8 or len(password) > 128:
            errors["password"] = "Password must be between 8 and 128 characters."

        if errors:
            raise CitizenAuthValidationError(fields=errors)

        now = self._now_utc_naive()
        expires_at = now + timedelta(seconds=self._ttl_seconds)
        raw_token = generate_session_token()
        token_hash = hash_session_token(raw_token)
        csrf_token = generate_csrf_token()

        citizen_id = f"CIT-{uuid.uuid4().hex[:12].upper()}"
        pw_hash = hash_password(password, method=self._hash_method)

        try:
            with self._db.session() as session, session.begin():
                existing = session.execute(
                    select(Citizen.citizen_id).where(Citizen.email == email)
                ).first()
                if existing is not None:
                    raise CitizenConflictError(
                        fields={"email": "This email address is already registered."}
                    )

                citizen = Citizen(
                    citizen_id=citizen_id,
                    full_name=full_name,
                    email=email,
                    mobile_number=mobile,
                    password_hash=pw_hash,
                    account_status=CITIZEN_STATUS_ACTIVE,
                    created_at=now,
                    updated_at=now,
                )
                session.add(citizen)
                session.flush()

                session.add(
                    CitizenSession(
                        session_token_hash=token_hash,
                        csrf_token=csrf_token,
                        citizen_id=citizen.citizen_id,
                        created_at=now,
                        expires_at=expires_at,
                    )
                )

                return {
                    "raw_session_token": raw_token,
                    "csrf_token": csrf_token,
                    "expires_at": _format_utc_iso(expires_at),
                    "citizen": _serialize_citizen(citizen),
                }
        except CitizenAuthError:
            raise
        except IntegrityError as exc:
            raise CitizenConflictError(
                fields={"email": "This email address is already registered."}
            ) from exc
        except SQLAlchemyError as exc:
            logger.exception("Database error during citizen registration")
            raise CitizenAuthServiceUnavailableError() from exc

    def authenticate(
        self, payload: dict, prior_session_token: Optional[str] = None
    ) -> Dict[str, object]:
        if not isinstance(payload, dict):
            raise CitizenAuthValidationError("Invalid login request.")

        errors: Dict[str, str] = {}
        email = str(payload.get("email") or "").strip().lower()
        password = payload.get("password") if isinstance(payload.get("password"), str) else ""

        if not email or not _EMAIL_RE.match(email):
            errors["email"] = "Enter a valid email address."
        if not password or len(password) > 128:
            errors["password"] = "Password is required."
        if errors:
            raise CitizenAuthValidationError(fields=errors)

        now = self._now_utc_naive()
        expires_at = now + timedelta(seconds=self._ttl_seconds)
        raw_token = generate_session_token()
        token_hash = hash_session_token(raw_token)
        csrf_token = generate_csrf_token()

        try:
            with self._db.session() as session, session.begin():
                if prior_session_token:
                    prior_hash = hash_session_token(prior_session_token)
                    session.execute(
                        update(CitizenSession)
                        .where(
                            CitizenSession.session_token_hash == prior_hash,
                            CitizenSession.revoked_at.is_(None),
                        )
                        .values(revoked_at=now)
                    )

                citizen = session.execute(
                    select(Citizen).where(Citizen.email == email)
                ).scalar_one_or_none()

                stored_hash = citizen.password_hash if citizen is not None else None
                if not verify_password_constant_time(stored_hash, password):
                    raise InvalidCitizenCredentialsError()

                if citizen.account_status != CITIZEN_STATUS_ACTIVE:
                    raise CitizenAccountDisabledError()

                session.add(
                    CitizenSession(
                        session_token_hash=token_hash,
                        csrf_token=csrf_token,
                        citizen_id=citizen.citizen_id,
                        created_at=now,
                        expires_at=expires_at,
                    )
                )

                return {
                    "raw_session_token": raw_token,
                    "csrf_token": csrf_token,
                    "expires_at": _format_utc_iso(expires_at),
                    "citizen": _serialize_citizen(citizen),
                }
        except CitizenAuthError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error during citizen login")
            raise CitizenAuthServiceUnavailableError() from exc

    def verify_session(self, raw_token: str) -> Dict[str, object]:
        if not raw_token:
            raise CitizenUnauthenticatedError()
        now = self._now_utc_naive()
        token_hash = hash_session_token(raw_token)

        try:
            with self._db.session() as session:
                row = session.execute(
                    select(CitizenSession, Citizen)
                    .join(Citizen, Citizen.citizen_id == CitizenSession.citizen_id)
                    .where(CitizenSession.session_token_hash == token_hash)
                ).first()
                if row is None:
                    raise CitizenUnauthenticatedError()
                sess, citizen = row
                if sess.revoked_at is not None or sess.expires_at <= now:
                    raise CitizenUnauthenticatedError("Your session has expired. Please sign in again.")
                if citizen.account_status != CITIZEN_STATUS_ACTIVE:
                    raise CitizenAccountDisabledError()

                return {
                    "csrf_token": sess.csrf_token,
                    "expires_at": _format_utc_iso(sess.expires_at),
                    "citizen": _serialize_citizen(citizen),
                }
        except CitizenAuthError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error verifying citizen session")
            raise CitizenAuthServiceUnavailableError() from exc

    def logout(self, raw_token: str) -> None:
        if not raw_token:
            return
        now = self._now_utc_naive()
        token_hash = hash_session_token(raw_token)
        try:
            with self._db.session() as session, session.begin():
                session.execute(
                    update(CitizenSession)
                    .where(
                        CitizenSession.session_token_hash == token_hash,
                        CitizenSession.revoked_at.is_(None),
                    )
                    .values(revoked_at=now)
                )
        except SQLAlchemyError:
            logger.exception("Database error during citizen logout")

    def get_profile(self, citizen_id: str) -> Dict[str, object]:
        try:
            with self._db.session() as session:
                citizen = session.get(Citizen, citizen_id)
                if citizen is None:
                    raise CitizenUnauthenticatedError()
                return _serialize_citizen(citizen)
        except CitizenAuthError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error loading citizen profile")
            raise CitizenAuthServiceUnavailableError() from exc

    def update_profile(self, citizen_id: str, payload: dict) -> Dict[str, object]:
        if not isinstance(payload, dict):
            raise CitizenAuthValidationError("Invalid profile update request.")

        errors: Dict[str, str] = {}
        full_name = str(payload.get("full_name") or "").strip()
        mobile = _normalize_mobile(payload.get("mobile_number"))

        if len(full_name) < 2 or len(full_name) > 120:
            errors["full_name"] = "Full name must be between 2 and 120 characters."
        if not mobile or not _MOBILE_RE.match(mobile):
            errors["mobile_number"] = "Enter a valid mobile number (7 to 20 digits/characters)."
        if errors:
            raise CitizenAuthValidationError(fields=errors)

        now = self._now_utc_naive()
        try:
            with self._db.session() as session, session.begin():
                citizen = session.get(Citizen, citizen_id)
                if citizen is None:
                    raise CitizenUnauthenticatedError()
                citizen.full_name = full_name
                citizen.mobile_number = mobile
                citizen.updated_at = now
                session.flush()
                return _serialize_citizen(citizen)
        except CitizenAuthError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error updating citizen profile")
            raise CitizenAuthServiceUnavailableError() from exc

    def update_password(self, citizen_id: str, payload: dict) -> None:
        if not isinstance(payload, dict):
            raise CitizenAuthValidationError("Invalid password update request.")

        current_pw = payload.get("current_password") if isinstance(payload.get("current_password"), str) else ""
        new_pw = payload.get("new_password") if isinstance(payload.get("new_password"), str) else ""
        errors: Dict[str, str] = {}
        if not current_pw:
            errors["current_password"] = "Current password is required."
        if len(new_pw) < 8 or len(new_pw) > 128:
            errors["new_password"] = "New password must be between 8 and 128 characters."
        if errors:
            raise CitizenAuthValidationError(fields=errors)

        now = self._now_utc_naive()
        try:
            with self._db.session() as session, session.begin():
                citizen = session.get(Citizen, citizen_id)
                if citizen is None:
                    raise CitizenUnauthenticatedError()
                if not verify_password_constant_time(citizen.password_hash, current_pw):
                    raise CitizenAuthValidationError(
                        "Current password is incorrect.",
                        fields={"current_password": "Current password is incorrect."},
                    )
                citizen.password_hash = hash_password(new_pw, method=self._hash_method)
                citizen.updated_at = now
        except CitizenAuthError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error updating citizen password")
            raise CitizenAuthServiceUnavailableError() from exc

    def set_account_status(self, citizen_id: str, new_status: str) -> Dict[str, object]:
        normalized = str(new_status or "").strip().upper()
        if normalized not in {CITIZEN_STATUS_ACTIVE, CITIZEN_STATUS_DISABLED}:
            raise CitizenAuthValidationError(
                "Invalid account status.",
                fields={"account_status": "Status must be ACTIVE or DISABLED."},
            )
        now = self._now_utc_naive()
        try:
            with self._db.session() as session, session.begin():
                citizen = session.get(Citizen, citizen_id)
                if citizen is None:
                    raise CitizenUnauthenticatedError()
                citizen.account_status = normalized
                citizen.updated_at = now
                if normalized == CITIZEN_STATUS_DISABLED:
                    session.execute(
                        update(CitizenSession)
                        .where(
                            CitizenSession.citizen_id == citizen_id,
                            CitizenSession.revoked_at.is_(None),
                        )
                        .values(revoked_at=now)
                    )
                session.flush()
                return _serialize_citizen(citizen)
        except CitizenAuthError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error updating citizen account status")
            raise CitizenAuthServiceUnavailableError() from exc
