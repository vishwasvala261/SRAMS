"""
Genuine Department Administrator & Civil Engineer authentication, token revocation,
and server-side jurisdiction resolution.

Uses persisted `departments`, `administrators`, `civil_engineers`, and `revoked_auth_tokens`
with constant-time `scrypt` password verification (`app.utils.security`) and `itsdangerous`
HMAC-SHA256 timed bearer tokens carrying `jti` revocation identifiers.
Never accepts client-supplied jurisdiction overrides and never claims unimplemented citizen accounts.
"""

import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import and_, inspect as sa_inspect, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import Database
from ..gis.boundaries import normalize_region_key
from ..models import Administrator, CivilEngineer, Department, Engineer, RevokedAuthToken
from ..models.gis import AdminRegion
from ..utils.security import hash_password, verify_password
from ..utils.validators import EMAIL_PATTERN, MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH

TOKEN_SALT = "srams-dept-admin-auth-v1"
_ENG_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _new_engineer_code() -> str:
    suffix = "".join(secrets.choice(_ENG_ALPHABET) for _ in range(8))
    return f"ENG-{suffix}"


class AuthError(Exception):
    def __init__(self, status: int, code: str, message: str, fields: Optional[Dict[str, str]] = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.fields = fields or {}


def resolve_department_gis_scope(session: Session, dept: Department) -> Dict[str, object]:
    """
    Map a verified Department record (`state_code`, `district_id`, `governing_body_id`,
    `governing_body_name`) to persisted `admin_regions` UUIDs on the server side.
    """
    muni_key = normalize_region_key(dept.governing_body_name)
    muni_candidates = [muni_key]
    for suffix in ("municipalcorporation", "municipalcouncil", "nagarpanchayat", "cantonmentboard"):
        if muni_key.endswith(suffix) and len(muni_key) > len(suffix):
            stripped = muni_key[: -len(suffix)]
            if stripped:
                muni_candidates.append(stripped)

    authorized_ids: List[str] = []

    muni_rows = (
        session.execute(
            select(AdminRegion.region_id).where(
                AdminRegion.region_type == "municipality",
                or_(
                    AdminRegion.lgd_code == str(dept.governing_body_id),
                    AdminRegion.name_key.in_(muni_candidates),
                ),
            )
        )
        .scalars()
        .all()
    )
    authorized_ids.extend(str(rid) for rid in muni_rows)

    scope_level = "municipality" if authorized_ids else None

    dist_rows = (
        session.execute(
            select(AdminRegion.region_id).where(
                AdminRegion.region_type == "district",
                or_(
                    AdminRegion.lgd_code == str(dept.district_id),
                    AdminRegion.name_key == normalize_region_key(dept.district_name),
                ),
            )
        )
        .scalars()
        .all()
    )
    if not authorized_ids and dist_rows:
        authorized_ids.extend(str(rid) for rid in dist_rows)
        scope_level = "district"

    state_region_id = session.execute(
        select(AdminRegion.region_id).where(
            AdminRegion.region_type.in_(("state", "union_territory")),
            or_(
                AdminRegion.lgd_code == str(dept.state_code),
                AdminRegion.name_key == normalize_region_key(dept.state_name),
            ),
        )
    ).scalar_one_or_none()

    return {
        "scope_level": scope_level or "unmapped",
        "state_region_id": str(state_region_id) if state_region_id else None,
        "district_region_ids": [str(r) for r in dist_rows],
        "authorized_region_ids": list(dict.fromkeys(authorized_ids)),
    }


class AuthService:
    def __init__(
        self,
        database: Database,
        secret_key: str,
        token_max_age_seconds: int = 8 * 3600,
        password_hash_method: str = "scrypt",
    ):
        self._db = database
        self._serializer = URLSafeTimedSerializer(secret_key, salt=TOKEN_SALT)
        self._max_age = int(token_max_age_seconds)
        self._hash_method = password_hash_method

    def _build_admin_principal(
        self, dept: Department, admin: Administrator, gis_scope: Dict[str, object]
    ) -> Dict[str, object]:
        return {
            "role_type": "administration",
            "department_id": dept.department_id,
            "administration_id": admin.administration_id,
            "role": admin.role,
            "admin_number": int(admin.admin_number),
            "department_name": dept.department_name,
            "state_code": dept.state_code,
            "state_name": dept.state_name,
            "district_id": dept.district_id,
            "district_name": dept.district_name,
            "governing_body_id": dept.governing_body_id,
            "governing_body_name": dept.governing_body_name,
            "governing_body_type": dept.governing_body_type,
            "scope_level": gis_scope["scope_level"],
            "authorized_region_ids": gis_scope["authorized_region_ids"],
        }

    def _build_engineer_principal(
        self,
        dept: Department,
        eng,
        gis_scope: Dict[str, object],
    ) -> Dict[str, object]:
        dept_allowed = list(gis_scope["authorized_region_ids"])
        eng_code = getattr(eng, "engineer_code", None) or eng.engineer_id
        designation = (
            getattr(eng, "designation", None)
            or getattr(eng, "other_qualification", None)
            or getattr(eng, "qualification", None)
            or "Municipal Civil Engineer"
        )
        try:
            configured = json.loads(getattr(eng, "assigned_region_ids_json", "[]") or "[]")
            if isinstance(configured, list) and configured:
                dept_set = set(dept_allowed)
                effective_ids = [str(r) for r in configured if str(r) in dept_set]
            else:
                effective_ids = dept_allowed
        except Exception:
            effective_ids = dept_allowed

        return {
            "role_type": "civil_engineer",
            "engineer_id": eng.engineer_id,
            "engineer_code": eng_code,
            "full_name": eng.full_name,
            "email": eng.email,
            "designation": designation,
            "role": designation,
            "department_id": dept.department_id,
            "department_name": dept.department_name,
            "state_code": dept.state_code,
            "state_name": dept.state_name,
            "district_id": dept.district_id,
            "district_name": dept.district_name,
            "governing_body_id": dept.governing_body_id,
            "governing_body_name": dept.governing_body_name,
            "governing_body_type": dept.governing_body_type,
            "scope_level": gis_scope["scope_level"],
            "authorized_region_ids": effective_ids,
        }

    # ------------------------------------------------------------------ Administrator Auth
    def login(self, payload: object) -> Dict[str, object]:
        if not self._db.is_configured:
            raise AuthError(503, "SERVICE_UNAVAILABLE", "Authentication database is not configured.")
        if not isinstance(payload, dict):
            raise AuthError(400, "INVALID_REQUEST", "Valid credentials payload is required.")

        dept_id = str(payload.get("department_id", "")).strip()
        admin_id = str(payload.get("administration_id", "")).strip()
        password = str(payload.get("password", ""))
        if not dept_id or not admin_id or len(password) < MIN_PASSWORD_LENGTH:
            raise AuthError(
                400,
                "VALIDATION_ERROR",
                "Department ID, Administration ID, and password (minimum 8 characters) are required.",
            )

        with self._db.session() as session:
            dept = session.execute(
                select(Department).where(Department.department_id == dept_id)
            ).scalar_one_or_none()
            admin = (
                session.execute(
                    select(Administrator).where(
                        and_(
                            Administrator.department_id == dept_id,
                            Administrator.administration_id == admin_id,
                        )
                    )
                ).scalar_one_or_none()
                if dept is not None
                else None
            )

            if (
                dept is None
                or admin is None
                or dept.status != "ACTIVE"
                or admin.status != "ACTIVE"
                or not verify_password(dept.password_hash, password)
            ):
                raise AuthError(
                    401,
                    "INVALID_CREDENTIALS",
                    "Invalid Department ID, Administration ID, or password.",
                )

            gis_scope = resolve_department_gis_scope(session, dept)
            principal = self._build_admin_principal(dept, admin, gis_scope)

        token = self._serializer.dumps(
            {
                "jti": str(uuid.uuid4()),
                "role_type": "administration",
                "department_id": principal["department_id"],
                "administration_id": principal["administration_id"],
            }
        )
        return {
            "token": token,
            "token_type": "Bearer",
            "expires_in": self._max_age,
            "principal": principal,
        }

    # ------------------------------------------------------------------ Civil Engineer Auth & Provisioning
    def login_engineer(self, payload: object) -> Dict[str, object]:
        if not self._db.is_configured:
            raise AuthError(503, "SERVICE_UNAVAILABLE", "Authentication database is not configured.")
        if not isinstance(payload, dict):
            raise AuthError(400, "INVALID_REQUEST", "Valid engineer credentials payload is required.")

        identifier = str(
            payload.get("engineer_code") or payload.get("email") or payload.get("identifier") or ""
        ).strip()
        password = str(payload.get("password", ""))
        if not identifier or len(password) < MIN_PASSWORD_LENGTH:
            raise AuthError(
                400,
                "VALIDATION_ERROR",
                "Engineer Code or Email and password (minimum 8 characters) are required.",
            )

        with self._db.session() as session:
            eng = None
            if sa_inspect(session.get_bind()).has_table("civil_engineers"):
                eng = session.execute(
                    select(CivilEngineer).where(
                        or_(
                            CivilEngineer.engineer_code == identifier,
                            CivilEngineer.email == identifier.lower(),
                        )
                    )
                ).scalar_one_or_none()
            if eng is None and sa_inspect(session.get_bind()).has_table("engineers"):
                eng = session.execute(
                    select(Engineer).where(
                        or_(
                            Engineer.engineer_id == identifier.upper(),
                            Engineer.email == identifier.lower(),
                        )
                    )
                ).scalar_one_or_none()
            dept = (
                session.execute(
                    select(Department).where(Department.department_id == eng.department_id)
                ).scalar_one_or_none()
                if eng is not None
                else None
            )

            if (
                eng is None
                or dept is None
                or eng.status != "ACTIVE"
                or dept.status != "ACTIVE"
                or not verify_password(eng.password_hash, password)
            ):
                raise AuthError(
                    401,
                    "INVALID_CREDENTIALS",
                    "Invalid Engineer credentials or inactive account.",
                )

            gis_scope = resolve_department_gis_scope(session, dept)
            principal = self._build_engineer_principal(dept, eng, gis_scope)

        token = self._serializer.dumps(
            {
                "jti": str(uuid.uuid4()),
                "role_type": "civil_engineer",
                "engineer_id": principal["engineer_id"],
                "engineer_code": principal["engineer_code"],
                "department_id": principal["department_id"],
            }
        )
        return {
            "token": token,
            "token_type": "Bearer",
            "expires_in": self._max_age,
            "principal": principal,
        }

    def create_civil_engineer(
        self, admin_principal: Dict[str, object], payload: object
    ) -> Dict[str, object]:
        if admin_principal.get("role_type") != "administration":
            raise AuthError(
                403,
                "ADMIN_ROLE_REQUIRED",
                "Only verified Department Administrators can create Civil Engineer accounts.",
            )
        if not isinstance(payload, dict):
            raise AuthError(400, "INVALID_REQUEST", "Valid engineer payload is required.")

        full_name = str(payload.get("full_name", "")).strip()
        email = str(payload.get("email", "")).strip().lower()
        designation = str(payload.get("designation", "Municipal Civil Engineer")).strip()
        password = str(payload.get("password", ""))
        fields: Dict[str, str] = {}

        if len(full_name) < 3 or len(full_name) > 120:
            fields["full_name"] = "Full name must be between 3 and 120 characters."
        if not email or len(email) > 254 or not EMAIL_PATTERN.match(email):
            fields["email"] = "Enter a valid engineer email address."
        if len(designation) < 2 or len(designation) > 100:
            fields["designation"] = "Designation must be between 2 and 100 characters."
        if len(password) < MIN_PASSWORD_LENGTH or len(password) > MAX_PASSWORD_LENGTH:
            fields["password"] = "Password must be between 8 and 128 characters."
        if fields:
            raise AuthError(400, "VALIDATION_ERROR", "Please correct highlighted fields.", fields=fields)

        dept_id = str(admin_principal["department_id"])
        pw_hash = hash_password(password, self._hash_method)

        with self._db.session() as session:
            with session.begin():
                dept = session.execute(
                    select(Department).where(Department.department_id == dept_id)
                ).scalar_one_or_none()
                if dept is None or dept.status != "ACTIVE":
                    raise AuthError(403, "INACTIVE_DEPARTMENT", "Department account is inactive.")

                gis_scope = resolve_department_gis_scope(session, dept)
                dept_allowed = list(gis_scope["authorized_region_ids"])
                req_regions = payload.get("assigned_region_ids")
                if isinstance(req_regions, list) and req_regions:
                    req_clean = [str(r).strip() for r in req_regions if str(r).strip()]
                    if any(r not in dept_allowed for r in req_clean):
                        raise AuthError(
                            403,
                            "JURISDICTION_FORBIDDEN",
                            "Cannot assign regions outside your department's server-verified jurisdiction.",
                        )
                    assigned_ids = req_clean
                else:
                    assigned_ids = dept_allowed

                eng = CivilEngineer(
                    engineer_code=_new_engineer_code(),
                    department_id=dept_id,
                    full_name=full_name,
                    email=email,
                    designation=designation,
                    password_hash=pw_hash,
                    assigned_region_ids_json=json.dumps(assigned_ids),
                    status="ACTIVE",
                )
                session.add(eng)
                try:
                    session.flush()
                except IntegrityError as exc:
                    raise AuthError(
                        409,
                        "DUPLICATE_ENGINEER",
                        "An engineer with this email already exists.",
                    ) from exc

                return {
                    "engineer_id": eng.engineer_id,
                    "engineer_code": eng.engineer_code,
                    "department_id": eng.department_id,
                    "full_name": eng.full_name,
                    "email": eng.email,
                    "designation": eng.designation,
                    "assigned_region_ids": assigned_ids,
                    "status": eng.status,
                    "created_at": eng.created_at.isoformat() if eng.created_at else None,
                }

    def list_civil_engineers(self, admin_principal: Dict[str, object]) -> List[Dict[str, object]]:
        if admin_principal.get("role_type") != "administration":
            raise AuthError(
                403,
                "ADMIN_ROLE_REQUIRED",
                "Only verified Department Administrators can view department engineers.",
            )
        dept_id = str(admin_principal["department_id"])
        with self._db.session() as session:
            rows = (
                session.execute(
                    select(CivilEngineer)
                    .where(CivilEngineer.department_id == dept_id)
                    .order_by(CivilEngineer.created_at.desc())
                )
                .scalars()
                .all()
            )
            return [
                {
                    "engineer_id": r.engineer_id,
                    "engineer_code": r.engineer_code,
                    "department_id": r.department_id,
                    "full_name": r.full_name,
                    "email": r.email,
                    "designation": r.designation,
                    "assigned_region_ids": json.loads(r.assigned_region_ids_json or "[]"),
                    "status": r.status,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]

    def set_engineer_status(
        self,
        admin_principal: Dict[str, object],
        engineer_id: str,
        next_status: str,
    ) -> Dict[str, object]:
        """Activate (`ACTIVE`) or deactivate (`DISABLED`) a Civil Engineer within the admin's department."""
        if admin_principal.get("role_type") != "administration":
            raise AuthError(
                403,
                "ADMIN_ROLE_REQUIRED",
                "Only verified Department Administrators can activate or disable Civil Engineers.",
            )
        normalized = str(next_status or "").strip().upper()
        if normalized not in {"ACTIVE", "DISABLED"}:
            raise AuthError(400, "INVALID_STATUS", "Account status must be ACTIVE or DISABLED.")

        dept_id = str(admin_principal["department_id"])
        with self._db.session() as session:
            with session.begin():
                eng = session.execute(
                    select(CivilEngineer).where(CivilEngineer.engineer_id == engineer_id)
                ).scalar_one_or_none()
                if eng is None:
                    raise AuthError(404, "ENGINEER_NOT_FOUND", "Civil Engineer account not found.")
                if eng.department_id != dept_id:
                    raise AuthError(
                        403,
                        "JURISDICTION_FORBIDDEN",
                        "Cannot modify Civil Engineers outside your department.",
                    )
                eng.status = normalized
                session.flush()
                return {
                    "engineer_id": eng.engineer_id,
                    "engineer_code": eng.engineer_code,
                    "department_id": eng.department_id,
                    "full_name": eng.full_name,
                    "email": eng.email,
                    "designation": eng.designation,
                    "assigned_region_ids": json.loads(eng.assigned_region_ids_json or "[]"),
                    "status": eng.status,
                }

    # ------------------------------------------------------------------ Verification & Revocation
    def verify_request_token(
        self,
        token: Optional[str],
        required_role_types: Optional[Sequence[str]] = None,
    ) -> Dict[str, object]:
        if not token:
            raise AuthError(401, "UNAUTHENTICATED", "Bearer authentication token is required.")
        if not self._db.is_configured:
            raise AuthError(503, "SERVICE_UNAVAILABLE", "Authentication database is not configured.")

        try:
            claims = self._serializer.loads(token, max_age=self._max_age)
        except SignatureExpired as exc:
            raise AuthError(401, "TOKEN_EXPIRED", "Session expired. Please sign in again.") from exc
        except BadSignature as exc:
            raise AuthError(401, "INVALID_TOKEN", "Invalid authentication token.") from exc

        jti = str(claims.get("jti", "")).strip()
        role_type = str(claims.get("role_type", "administration")).strip()

        if required_role_types and role_type not in required_role_types:
            raise AuthError(
                403,
                "FORBIDDEN_ROLE",
                f"This operation requires role: {', '.join(required_role_types)}.",
            )

        with self._db.session() as session:
            if jti and session.get(RevokedAuthToken, jti) is not None:
                raise AuthError(401, "TOKEN_REVOKED", "Session has been signed out or revoked.")

            if role_type == "civil_engineer":
                eng_id = str(claims.get("engineer_id", "")).strip()
                dept_id = str(claims.get("department_id", "")).strip()
                eng = None
                if sa_inspect(session.get_bind()).has_table("civil_engineers"):
                    eng = session.execute(
                        select(CivilEngineer).where(
                            and_(
                                CivilEngineer.engineer_id == eng_id,
                                CivilEngineer.department_id == dept_id,
                            )
                        )
                    ).scalar_one_or_none()
                if eng is None and sa_inspect(session.get_bind()).has_table("engineers"):
                    eng = session.execute(
                        select(Engineer).where(
                            and_(
                                Engineer.engineer_id == eng_id,
                                Engineer.department_id == dept_id,
                            )
                        )
                    ).scalar_one_or_none()
                dept = (
                    session.execute(
                        select(Department).where(Department.department_id == dept_id)
                    ).scalar_one_or_none()
                    if eng is not None
                    else None
                )
                if eng is None or dept is None or eng.status != "ACTIVE" or dept.status != "ACTIVE":
                    raise AuthError(401, "INVALID_TOKEN", "Civil Engineer session is no longer active.")
                gis_scope = resolve_department_gis_scope(session, dept)
                return self._build_engineer_principal(dept, eng, gis_scope)

            dept_id = str(claims.get("department_id", "")).strip()
            admin_id = str(claims.get("administration_id", "")).strip()
            dept = session.execute(
                select(Department).where(Department.department_id == dept_id)
            ).scalar_one_or_none()
            admin = (
                session.execute(
                    select(Administrator).where(
                        and_(
                            Administrator.department_id == dept_id,
                            Administrator.administration_id == admin_id,
                        )
                    )
                ).scalar_one_or_none()
                if dept is not None
                else None
            )
            if dept is None or admin is None or dept.status != "ACTIVE" or admin.status != "ACTIVE":
                raise AuthError(401, "INVALID_TOKEN", "Administrator session is no longer active.")

            gis_scope = resolve_department_gis_scope(session, dept)
            return self._build_admin_principal(dept, admin, gis_scope)

    def revoke_token(self, token: Optional[str]) -> bool:
        """Persist `jti` into `revoked_auth_tokens` so signed-out bearer tokens cannot be replayed."""
        if not token or token == "__malformed__" or not self._db.is_configured:
            return False
        try:
            claims = self._serializer.loads(token, max_age=self._max_age)
        except Exception:
            return False

        jti = str(claims.get("jti", "")).strip()
        if not jti:
            return False
        role_type = str(claims.get("role_type", "administration"))
        subject = str(
            claims.get("administration_id")
            or claims.get("engineer_code")
            or claims.get("department_id")
            or "unknown"
        )
        expires_at = _utc_now() + timedelta(seconds=self._max_age)

        with self._db.session() as session:
            with session.begin():
                if session.get(RevokedAuthToken, jti) is None:
                    session.add(
                        RevokedAuthToken(
                            jti=jti,
                            token_subject=subject[:128],
                            role_type=role_type[:32],
                            expires_at=expires_at,
                        )
                    )
        return True


def extract_bearer_token(auth_header: Optional[str]) -> Optional[str]:
    raw = str(auth_header or "").strip()
    if not raw:
        return None
    parts = raw.split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return "__malformed__"
    return parts[1].strip() or "__malformed__"
