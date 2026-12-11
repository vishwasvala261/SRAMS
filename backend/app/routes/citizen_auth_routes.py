"""
Citizen authentication & profile endpoints:
  - POST  /api/citizen/auth/register
  - POST  /api/citizen/auth/login
  - GET   /api/citizen/auth/me
  - POST  /api/citizen/auth/logout
  - GET   /api/citizen/profile
  - PUT   /api/citizen/profile
  - PUT   /api/citizen/profile/password
  - PATCH /api/citizen/profile/status
"""

from flask import Blueprint, current_app, g, jsonify, request

from ..services.citizen_auth_service import CitizenAuthError
from ..utils.session_manager import (
    clear_citizen_session,
    establish_citizen_session,
    is_valid_csrf_request,
    read_citizen_session_token,
    require_citizen_auth,
)

bp = Blueprint("citizen_auth", __name__)


def _json_no_store(payload: dict, status: int = 200):
    response = jsonify(payload)
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def _error_response(status: int, code: str, message: str, fields=None):
    body = {
        "success": False,
        "authenticated": False,
        "error": {"code": code, "message": message},
    }
    if fields:
        body["error"]["fields"] = fields
    return _json_no_store(body, status)


@bp.post("/api/citizen/auth/register")
def citizen_register():
    srams = current_app.extensions["srams"]
    config = srams["config"]
    origin = request.headers.get("Origin", "").strip()
    if origin and origin not in config.allowed_origins:
        return _error_response(403, "FORBIDDEN_ORIGIN", "Request origin is not permitted.")

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid registration request.")

    try:
        result = srams["citizen_auth"].register(payload)
    except CitizenAuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error during citizen registration")
        return _error_response(
            500, "REGISTRATION_FAILED", "Unable to register right now. Please try again."
        )

    establish_citizen_session(result["raw_session_token"])
    return _json_no_store(
        {
            "success": True,
            "authenticated": True,
            "message": "Citizen account registered successfully.",
            "csrf_token": result["csrf_token"],
            "session": {"expires_at": result["expires_at"]},
            "citizen": result["citizen"],
        },
        status=201,
    )


@bp.post("/api/citizen/auth/login")
def citizen_login():
    srams = current_app.extensions["srams"]
    config = srams["config"]
    origin = request.headers.get("Origin", "").strip()
    if origin and origin not in config.allowed_origins:
        return _error_response(403, "FORBIDDEN_ORIGIN", "Request origin is not permitted.")

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid login request.")

    prior_token = read_citizen_session_token()
    try:
        result = srams["citizen_auth"].authenticate(payload, prior_session_token=prior_token)
    except CitizenAuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error during citizen login")
        return _error_response(
            500, "AUTHENTICATION_FAILED", "Unable to log in right now. Please try again."
        )

    establish_citizen_session(result["raw_session_token"])
    return _json_no_store(
        {
            "success": True,
            "authenticated": True,
            "message": "Signed in successfully.",
            "csrf_token": result["csrf_token"],
            "session": {"expires_at": result["expires_at"]},
            "citizen": result["citizen"],
        },
        status=200,
    )


@bp.get("/api/citizen/auth/me")
def current_citizen_session():
    raw_token = read_citizen_session_token()
    if not raw_token:
        return _error_response(401, "UNAUTHORIZED", "Authentication required.")

    auth_service = current_app.extensions["srams"]["citizen_auth"]
    try:
        verified = auth_service.verify_session(raw_token)
    except CitizenAuthError as exc:
        clear_citizen_session()
        return _error_response(exc.status, exc.code, exc.message)
    except Exception:
        current_app.logger.exception("Unexpected error during citizen session check")
        return _error_response(
            500, "SESSION_CHECK_FAILED", "Unable to verify session right now."
        )

    return _json_no_store(
        {
            "success": True,
            "authenticated": True,
            "csrf_token": verified["csrf_token"],
            "session": {"expires_at": verified["expires_at"]},
            "citizen": verified["citizen"],
        },
        status=200,
    )


@bp.post("/api/citizen/auth/logout")
def citizen_logout():
    srams = current_app.extensions["srams"]
    auth_service = srams["citizen_auth"]
    config = srams["config"]

    raw_token = read_citizen_session_token()
    if raw_token:
        try:
            verified = auth_service.verify_session(raw_token)
            if not is_valid_csrf_request(verified["csrf_token"], config.allowed_origins):
                return _error_response(
                    403,
                    "CSRF_INVALID",
                    "Invalid or missing security token. Please refresh and try again.",
                )
        except CitizenAuthError:
            pass
        auth_service.logout(raw_token)

    clear_citizen_session()
    return _json_no_store({"success": True, "authenticated": False, "message": "Signed out."}, 200)


@bp.get("/api/citizen/profile")
@require_citizen_auth
def get_citizen_profile():
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    try:
        profile = current_app.extensions["srams"]["citizen_auth"].get_profile(citizen_id)
    except CitizenAuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, "citizen": profile}, 200)


@bp.put("/api/citizen/profile")
@require_citizen_auth
def update_citizen_profile():
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    payload = request.get_json(silent=True) or {}
    try:
        profile = current_app.extensions["srams"]["citizen_auth"].update_profile(citizen_id, payload)
    except CitizenAuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store(
        {"success": True, "message": "Profile updated.", "citizen": profile}, 200
    )


@bp.put("/api/citizen/profile/password")
@require_citizen_auth
def update_citizen_password():
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    payload = request.get_json(silent=True) or {}
    try:
        current_app.extensions["srams"]["citizen_auth"].update_password(citizen_id, payload)
    except CitizenAuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, "message": "Password updated successfully."}, 200)


@bp.patch("/api/citizen/profile/status")
@require_citizen_auth
def update_citizen_account_status():
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    payload = request.get_json(silent=True) or {}
    new_status = payload.get("account_status", "")
    try:
        profile = current_app.extensions["srams"]["citizen_auth"].set_account_status(
            citizen_id, new_status
        )
    except CitizenAuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)

    if profile["account_status"] == "DISABLED":
        clear_citizen_session()
    return _json_no_store(
        {"success": True, "message": "Account status updated.", "citizen": profile}, 200
    )
