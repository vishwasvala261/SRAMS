"""Municipal Civil Engineer authentication endpoints (`/api/engineers/*`)."""

from flask import Blueprint, current_app, jsonify, request

from ..services.auth_service import AuthError, extract_bearer_token

bp = Blueprint("engineers", __name__, url_prefix="/api/engineers")


def _error_response(status: int, code: str, message: str, fields=None):
    body = {"success": False, "error": {"code": code, "message": message}}
    if fields:
        body["error"]["fields"] = fields
    response = jsonify(body)
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/login")
def login_civil_engineer():
    """Authenticate an active Municipal Civil Engineer (`engineer_code` or `email` + password)."""
    max_reg_bytes = current_app.extensions["srams"]["config"].registration_max_content_length
    if request.content_length and request.content_length > max_reg_bytes:
        return _error_response(413, "INVALID_REQUEST", "Invalid authentication request.")

    payload = request.get_json(silent=True)
    auth_service = current_app.extensions["srams"]["auth"]
    try:
        result = auth_service.login_engineer(payload)
    except AuthError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error during engineer login")
        return _error_response(500, "AUTH_FAILED", "Unable to verify credentials at this time.")

    response = jsonify({"success": True, **result})
    response.status_code = 200
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("/me")
def current_civil_engineer():
    """Return authenticated Civil Engineer principal and server-resolved GIS jurisdiction."""
    auth_service = current_app.extensions["srams"]["auth"]
    token = extract_bearer_token(request.headers.get("Authorization"))
    if token == "__malformed__":
        return _error_response(401, "INVALID_TOKEN", "Malformed Authorization Bearer header.")
    try:
        principal = auth_service.verify_request_token(token, required_role_types=("civil_engineer",))
    except AuthError as exc:
        return _error_response(exc.status, exc.code, exc.message)

    response = jsonify({"success": True, "principal": principal})
    response.status_code = 200
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/logout")
def logout_civil_engineer():
    """Revoke active Civil Engineer bearer token JTI in `revoked_auth_tokens`."""
    auth_service = current_app.extensions["srams"]["auth"]
    token = extract_bearer_token(request.headers.get("Authorization"))
    revoked = auth_service.revoke_token(token)
    response = jsonify(
        {
            "success": True,
            "revoked": revoked,
            "message": "Civil Engineer signed out and session token revoked.",
        }
    )
    response.status_code = 200
    response.headers["Cache-Control"] = "no-store"
    return response
