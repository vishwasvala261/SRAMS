"""Department registration endpoint. Thin: parse -> service -> JSON. No business logic here."""

from flask import Blueprint, current_app, jsonify, request

from ..services.registration_service import RegistrationError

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
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid registration request.")

    service = current_app.extensions["srams"]["registration"]
    try:
        result = service.register(payload)
    except RegistrationError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        # Log full details server-side only; never leak SQL / stack traces to the client.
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
