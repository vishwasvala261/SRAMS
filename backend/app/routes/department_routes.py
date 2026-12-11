"""Department registration, admin Bearer auth, and Civil Engineer provisioning endpoints."""

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import select

from ..models import Department
from ..services.auth_service import AuthError, extract_bearer_token
from ..services.registration_service import DUPLICATE_MUNICIPAL_BODY_MESSAGE, RegistrationError

bp = Blueprint("departments", __name__, url_prefix="/api/departments")


def _error_response(status: int, code: str, message: str, fields=None):
    body = {"success": False, "error": {"code": code, "message": message}}
    if fields:
        body["error"]["fields"] = fields
    response = jsonify(body)
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/register")
def register_department():
    cfg = current_app.extensions["srams"]["config"]
    if not cfg.allow_public_department_registration:
        supplied = request.headers.get("X-Bootstrap-Token", "").strip()
        if not cfg.registration_bootstrap_token or supplied != cfg.registration_bootstrap_token:
            return _error_response(
                403,
                "PUBLIC_REGISTRATION_DISABLED",
                "Public department registration is restricted; provision departments via CLI or authorized bootstrap token.",
            )
    max_reg_bytes = cfg.registration_max_content_length
    if request.content_length and request.content_length > max_reg_bytes:
        return _error_response(413, "INVALID_REQUEST", "Invalid registration request.")

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid registration request.")

    service = current_app.extensions["srams"]["registration"]
    try:
        result = service.register(payload)
    except RegistrationError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error during department registration")
        return _error_response(
            500, "REGISTRATION_FAILED", "Unable to complete registration. Please try again."
        )

    response = jsonify(
        {
            "success": True,
            "message": "Department registered successfully.",
            "department": result["department"],
            "administrators": result["administrators"],
        }
    )
    response.status_code = 201
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/login")
def login_department_admin():
    """Verify issued Department ID + Administration ID + password against `departments` / `administrators`."""
    max_reg_bytes = current_app.extensions["srams"]["config"].registration_max_content_length
    if request.content_length and request.content_length > max_reg_bytes:
        return _error_response(413, "INVALID_REQUEST", "Invalid authentication request.")

    payload = request.get_json(silent=True)
    auth_service = current_app.extensions["srams"]["auth"]
    try:
        result = auth_service.login(payload)
    except AuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error during department login")
        return _error_response(500, "AUTH_FAILED", "Unable to verify credentials at this time.")

    response = jsonify({"success": True, **result})
    response.status_code = 200
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("/me")
def current_department_admin():
    """Return authenticated Administrator principal and server-resolved GIS jurisdiction."""
    auth_service = current_app.extensions["srams"]["auth"]
    token = extract_bearer_token(request.headers.get("Authorization"))
    if token == "__malformed__":
        return _error_response(401, "INVALID_TOKEN", "Malformed Authorization Bearer header.")
    try:
        principal = auth_service.verify_request_token(token, required_role_types=("administration",))
    except AuthError as exc:
        return _error_response(exc.status, exc.code, exc.message)

    response = jsonify({"success": True, "principal": principal})
    response.status_code = 200
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/logout")
def logout_department_admin():
    """Revoke the active bearer token JTI in `revoked_auth_tokens` so replayed tokens are rejected."""
    auth_service = current_app.extensions["srams"]["auth"]
    token = extract_bearer_token(request.headers.get("Authorization"))
    revoked = auth_service.revoke_token(token)
    response = jsonify(
        {
            "success": True,
            "revoked": revoked,
            "message": "Signed out cleanly and invalidated bearer session.",
        }
    )
    response.status_code = 200
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("/check-municipal-body")
def check_municipal_body():
    state_id = request.args.get("state_id", "")
    district_id = request.args.get("district_id", "")
    governing_body_type = request.args.get("governing_body_type", "")
    governing_body_name = request.args.get("governing_body_name", "")

    service = current_app.extensions["srams"]["registration"]
    exists = service.is_municipal_body_registered(
        state_id=state_id,
        district_id=district_id,
        governing_body_type=governing_body_type,
        governing_body_name=governing_body_name,
    )
    response = jsonify(
        {
            "success": True,
            "exists": exists,
            "message": DUPLICATE_MUNICIPAL_BODY_MESSAGE if exists else None,
        }
    )
    response.status_code = 200
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("/engineers")
def list_department_engineers():
    """List Civil Engineers belonging exclusively to the authenticated Administrator's department."""
    auth_service = current_app.extensions["srams"]["auth"]
    token = extract_bearer_token(request.headers.get("Authorization"))
    if token == "__malformed__":
        return _error_response(401, "INVALID_TOKEN", "Malformed Authorization Bearer header.")
    try:
        principal = auth_service.verify_request_token(token, required_role_types=("administration",))
        items = auth_service.list_civil_engineers(principal)
    except AuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)

    response = jsonify({"success": True, "data": {"items": items}})
    response.status_code = 200
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/engineers")
def create_department_engineer():
    """Create a Municipal Civil Engineer account scoped strictly to the Admin's department jurisdiction."""
    auth_service = current_app.extensions["srams"]["auth"]
    token = extract_bearer_token(request.headers.get("Authorization"))
    if token == "__malformed__":
        return _error_response(401, "INVALID_TOKEN", "Malformed Authorization Bearer header.")
    payload = request.get_json(silent=True)
    try:
        principal = auth_service.verify_request_token(token, required_role_types=("administration",))
        created = auth_service.create_civil_engineer(principal, payload)
    except AuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error provisioning Civil Engineer")
        return _error_response(500, "ENGINEER_CREATE_FAILED", "Unable to provision Civil Engineer account.")

    response = jsonify({"success": True, "data": created})
    response.status_code = 201
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.patch("/engineers/<engineer_id>/status")
def update_department_engineer_status(engineer_id: str):
    """Activate or disable a department Civil Engineer (`ACTIVE` | `DISABLED`)."""
    auth_service = current_app.extensions["srams"]["auth"]
    token = extract_bearer_token(request.headers.get("Authorization"))
    if token == "__malformed__":
        return _error_response(401, "INVALID_TOKEN", "Malformed Authorization Bearer header.")
    payload = request.get_json(silent=True) or {}
    try:
        principal = auth_service.verify_request_token(token, required_role_types=("administration",))
        updated = auth_service.set_engineer_status(
            principal, engineer_id, str(payload.get("status", ""))
        )
    except AuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)

    response = jsonify({"success": True, "data": updated})
    response.status_code = 200
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("")
def list_departments():
    governing_body_id = (request.args.get("governing_body_id") or "").strip()
    items = []

    if governing_body_id:
        db = current_app.extensions["srams"]["database"]
        if db.is_configured:
            with db.session() as session:
                rows = session.execute(
                    select(
                        Department.department_id,
                        Department.department_name,
                        Department.governing_body_id,
                        Department.official_email,
                        Department.contact_number,
                    )
                    .where(
                        (Department.governing_body_id == governing_body_id)
                        & (Department.status == "ACTIVE")
                    )
                    .order_by(Department.department_name.asc())
                ).all()
                items = [
                    {
                        "department_id": r.department_id,
                        "department_name": r.department_name,
                        "governing_body_id": r.governing_body_id,
                        "official_email": r.official_email,
                        "contact_number": r.contact_number,
                    }
                    for r in rows
                ]

    response = jsonify(
        {
            "items": items,
            "meta": {
                "count": len(items),
                "governing_body_id": governing_body_id or None,
            },
        }
    )
    response.status_code = 200
    response.headers["Cache-Control"] = "no-store"
    return response
