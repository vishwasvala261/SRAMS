"""
Administration authentication & session endpoints:
  - POST /api/auth/login
  - GET  /api/auth/me
  - POST /api/auth/logout
Plus the minimal protected administration endpoint:
  - GET  /api/admin/portal
"""

from flask import Blueprint, current_app, g, jsonify, request

from ..services.authentication_service import AuthError
from ..utils.session_manager import (
    clear_browser_session,
    establish_browser_session,
    is_valid_csrf_request,
    read_browser_session_token,
    require_admin_auth,
)

bp = Blueprint("auth", __name__)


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


@bp.post("/api/auth/login")
def login():
    srams = current_app.extensions["srams"]
    config = srams["config"]
    origin = request.headers.get("Origin", "").strip()
    if origin and origin not in config.allowed_origins:
        return _error_response(403, "FORBIDDEN_ORIGIN", "Request origin is not permitted.")

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid login request.")

    prior_token = read_browser_session_token()
    auth_service = srams["authentication"]

    try:
        result = auth_service.authenticate(payload, prior_session_token=prior_token)
    except AuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error during administration login")
        return _error_response(
            500,
            "AUTHENTICATION_FAILED",
            "Unable to complete sign-in right now. Please try again shortly.",
        )

    establish_browser_session(result["raw_session_token"])

    return _json_no_store(
        {
            "success": True,
            "authenticated": True,
            "message": "Signed in successfully.",
            "csrf_token": result["csrf_token"],
            "session": {"expires_at": result["expires_at"]},
            "user": result["user"],
        },
        status=200,
    )


@bp.get("/api/auth/me")
def current_session():
    raw_token = read_browser_session_token()
    if not raw_token:
        return _error_response(401, "UNAUTHORIZED", "Authentication required.")

    auth_service = current_app.extensions["srams"]["authentication"]
    try:
        verified = auth_service.verify_session(raw_token)
    except AuthError as exc:
        clear_browser_session()
        return _error_response(exc.status, exc.code, exc.message)
    except Exception:
        current_app.logger.exception("Unexpected error during session verification")
        return _error_response(500, "SESSION_CHECK_FAILED", "Unable to verify session.")

    return _json_no_store(
        {
            "success": True,
            "authenticated": True,
            "csrf_token": verified["csrf_token"],
            "session": {"expires_at": verified["expires_at"]},
            "user": verified["user"],
        },
        status=200,
    )


@bp.post("/api/auth/logout")
def logout():
    srams = current_app.extensions["srams"]
    auth_service = srams["authentication"]
    config = srams["config"]

    raw_token = read_browser_session_token()
    if raw_token:
        try:
            active_ctx = auth_service.verify_session(raw_token)
        except AuthError:
            active_ctx = None

        # When an active authenticated session exists, enforce CSRF to prevent forced-logout CSRF
        if active_ctx is not None:
            if not is_valid_csrf_request(active_ctx["csrf_token"], config.allowed_origins):
                return _error_response(
                    403,
                    "CSRF_INVALID",
                    "Invalid or missing security token. Please refresh and try again.",
                )
        auth_service.revoke_session(raw_token)

    clear_browser_session()
    return _json_no_store(
        {
            "success": True,
            "authenticated": False,
            "message": "Signed out successfully.",
        },
        status=200,
    )


@bp.get("/api/admin/portal")
@require_admin_auth
def protected_admin_portal():
    """Minimal protected administration endpoint verifying server-side authorization."""
    ctx = g.admin_auth
    return _json_no_store(
        {
            "success": True,
            "authenticated": True,
            "portal": {
                "user": ctx["user"],
                "session": {"expires_at": ctx["expires_at"]},
            },
        },
        status=200,
    )
