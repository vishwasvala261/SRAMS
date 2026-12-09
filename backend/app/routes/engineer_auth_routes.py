"""
Civil Engineer authentication, session & details endpoints:
  - POST /api/engineer/auth/login
  - GET  /api/engineer/auth/me
  - POST /api/engineer/auth/logout
  - GET  /api/engineer/details
"""

from flask import Blueprint, current_app, g, jsonify, request

from ..services.engineer_auth_service import EngineerAuthError
from ..utils.session_manager import (
    clear_engineer_session,
    establish_engineer_session,
    is_valid_csrf_request,
    read_engineer_session_token,
    require_engineer_auth,
)

bp = Blueprint("engineer_auth", __name__)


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


@bp.post("/api/engineer/auth/login")
def engineer_login():
    srams = current_app.extensions["srams"]
    config = srams["config"]
    origin = request.headers.get("Origin", "").strip()
    if origin and origin not in config.allowed_origins:
        return _error_response(403, "FORBIDDEN_ORIGIN", "Request origin is not permitted.")

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid login request.")

    prior_token = read_engineer_session_token()
    auth_service = srams["engineer_auth"]

    try:
        result = auth_service.authenticate(payload, prior_session_token=prior_token)
    except EngineerAuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error during Civil Engineer login")
        return _error_response(
            500,
            "AUTHENTICATION_FAILED",
            "Unable to log in right now. Please try again.",
        )

    establish_engineer_session(result["raw_session_token"])

    return _json_no_store(
        {
            "success": True,
            "authenticated": True,
            "message": "Signed in successfully.",
            "csrf_token": result["csrf_token"],
            "session": {"expires_at": result["expires_at"]},
            "engineer": result["engineer"],
        },
        status=200,
    )


@bp.get("/api/engineer/auth/me")
def current_engineer_session():
    raw_token = read_engineer_session_token()
    if not raw_token:
        return _error_response(401, "UNAUTHORIZED", "Authentication required.")

    auth_service = current_app.extensions["srams"]["engineer_auth"]
    try:
        verified = auth_service.verify_session(raw_token)
    except EngineerAuthError as exc:
        clear_engineer_session()
        return _error_response(exc.status, exc.code, exc.message)
    except Exception:
        current_app.logger.exception("Unexpected error during Civil Engineer session verification")
        return _error_response(
            500, "SESSION_CHECK_FAILED", "Unable to verify session right now. Please try again."
        )

    return _json_no_store(
        {
            "success": True,
            "authenticated": True,
            "csrf_token": verified["csrf_token"],
            "session": {"expires_at": verified["expires_at"]},
            "engineer": verified["engineer"],
        },
        status=200,
    )


@bp.post("/api/engineer/auth/logout")
def engineer_logout():
    srams = current_app.extensions["srams"]
    auth_service = srams["engineer_auth"]
    config = srams["config"]

    raw_token = read_engineer_session_token()
    if raw_token:
        try:
            active_ctx = auth_service.verify_session(raw_token)
        except EngineerAuthError:
            active_ctx = None

        if active_ctx is not None:
            if not is_valid_csrf_request(active_ctx["csrf_token"], config.allowed_origins):
                return _error_response(
                    403,
                    "CSRF_INVALID",
                    "Invalid or missing security token. Please refresh and try again.",
                )
        auth_service.revoke_session(raw_token)

    clear_engineer_session()
    return _json_no_store(
        {
            "success": True,
            "authenticated": False,
            "message": "Logged out successfully.",
        },
        status=200,
    )


@bp.get("/api/engineer/details")
@require_engineer_auth
def get_engineer_details():
    """
    Protected endpoint returning Personal and Professional Details strictly for
    the engineer bound to the active server-side session.
    """
    ctx = g.engineer_auth
    return _json_no_store(
        {
            "success": True,
            "authenticated": True,
            "engineer": ctx["engineer"],
            "session": {"expires_at": ctx["expires_at"]},
        },
        status=200,
    )
