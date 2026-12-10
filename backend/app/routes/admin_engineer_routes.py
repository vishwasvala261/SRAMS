"""
Protected Administration Engineer Management endpoints:
  - GET  /api/admin/engineers  (any authenticated department administrator)
  - POST /api/admin/engineers  (strictly Primary Administrator of the department)
"""

from flask import Blueprint, current_app, g, jsonify, request

from ..services.engineer_service import EngineerError
from ..utils.session_manager import require_admin_auth

bp = Blueprint("admin_engineers", __name__, url_prefix="/api/admin/engineers")


def _json_no_store(payload: dict, status: int = 200):
    response = jsonify(payload)
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def _error_response(status: int, code: str, message: str, fields=None):
    body = {
        "success": False,
        "error": {"code": code, "message": message},
    }
    if fields:
        body["error"]["fields"] = fields
    return _json_no_store(body, status)


@bp.get("")
@require_admin_auth
def list_engineers():
    auth_user = g.admin_auth["user"]
    service = current_app.extensions["srams"]["engineers"]

    try:
        engineers = service.list_department_engineers(auth_user)
    except EngineerError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error while listing department engineers")
        return _error_response(
            500,
            "ENGINEER_LIST_FAILED",
            "Unable to load engineers right now. Please try again.",
        )

    return _json_no_store(
        {
            "success": True,
            "engineers": engineers,
        },
        status=200,
    )


@bp.post("")
@require_admin_auth
def create_engineer():
    auth_user = g.admin_auth["user"]
    current_app.logger.info(
        "Engineer registration request received (admin=%s, department=%s)",
        auth_user.get("administration_id"),
        auth_user.get("department_id"),
    )

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        current_app.logger.warning(
            "Engineer registration rejected: malformed JSON body (admin=%s)",
            auth_user.get("administration_id"),
        )
        return _error_response(400, "INVALID_REQUEST", "Invalid engineer creation request.")

    service = current_app.extensions["srams"]["engineers"]

    try:
        result = service.create_engineer(auth_user, payload)
    except EngineerError as exc:
        current_app.logger.warning(
            "Engineer registration did not succeed (code=%s, status=%s, admin=%s, department=%s)",
            exc.code,
            exc.status,
            auth_user.get("administration_id"),
            auth_user.get("department_id"),
        )
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception(
            "Unexpected error during engineer account creation (admin=%s, department=%s)",
            auth_user.get("administration_id"),
            auth_user.get("department_id"),
        )
        return _error_response(
            500,
            "ENGINEER_CREATE_FAILED",
            "Unable to create the account right now. Please try again.",
        )

    return _json_no_store(
        {
            "success": True,
            "message": "Civil Engineer account created successfully.",
            "engineer": result["engineer"],
            "credentials": {
                "engineer_id": result["engineer"]["engineer_id"],
                "temporary_password": result["temporary_password"],
            },
        },
        status=201,
    )
