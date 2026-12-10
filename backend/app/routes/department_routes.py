"""Department registration endpoint. Thin: parse -> service -> JSON. No business logic here."""

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import select

from ..models import Department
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


@bp.get("")
def list_departments():
    governing_body_id = (request.args.get("governing_body_id") or "").strip()
    items = []

    if governing_body_id:
        db = current_app.extensions["srams"]["db"]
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
