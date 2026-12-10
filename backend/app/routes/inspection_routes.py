"""
Protected Civil Engineer Inspection & Admin Inspection Read endpoints.
"""

from flask import Blueprint, current_app, g, jsonify, request, send_file

from ..services.inspection_service import InspectionError
from ..utils.session_manager import require_admin_auth, require_engineer_auth

bp = Blueprint("inspections", __name__)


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


def _service():
    return current_app.extensions["srams"]["inspections"]


@bp.get("/api/engineer/inspections/init")
@require_engineer_auth
def get_inspection_init():
    auth_engineer = g.engineer_auth["engineer"]
    assignment_id = request.args.get("assignment_id", "").strip() or None
    try:
        context = _service().get_initiation_context(auth_engineer, assignment_id=assignment_id)
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error loading inspection initiation context")
        return _error_response(
            500, "INSPECTION_INIT_FAILED", "Unable to start a new inspection right now."
        )
    return _json_no_store({"success": True, "context": context}, status=200)


@bp.get("/api/engineer/inspections/road-status")
@require_engineer_auth
def get_road_assignment_warning():
    auth_engineer = g.engineer_auth["engineer"]
    road_id = request.args.get("road_id", "")
    try:
        status_info = _service().check_road_assignment_warning(auth_engineer, road_id)
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error checking road assignment warning")
        return _json_no_store(
            {"success": True, "active_assignment_exists": False, "warning": ""}, status=200
        )
    return _json_no_store({"success": True, **status_info}, status=200)


@bp.get("/api/engineer/inspections")
@require_engineer_auth
def list_engineer_inspections():
    auth_engineer = g.engineer_auth["engineer"]
    status_filter = request.args.get("status", "").strip().upper() or None
    try:
        inspections = _service().list_engineer_inspections(
            auth_engineer, status_filter=status_filter
        )
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error listing engineer inspections")
        return _error_response(
            500, "INSPECTION_LIST_FAILED", "Unable to load inspections right now."
        )
    return _json_no_store({"success": True, "inspections": inspections}, status=200)


@bp.post("/api/engineer/inspections/draft")
@require_engineer_auth
def save_inspection_draft():
    auth_engineer = g.engineer_auth["engineer"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid inspection draft request.")
    try:
        inspection = _service().save_draft(auth_engineer, payload)
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error saving inspection draft")
        return _error_response(
            500, "INSPECTION_DRAFT_FAILED", "Unable to save the draft right now. Please try again."
        )
    return _json_no_store({"success": True, "inspection": inspection}, status=200)


@bp.get("/api/engineer/inspections/<inspection_id>")
@require_engineer_auth
def get_engineer_inspection(inspection_id: str):
    auth_engineer = g.engineer_auth["engineer"]
    try:
        inspection = _service().get_engineer_inspection(auth_engineer, inspection_id)
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error loading inspection %s", inspection_id)
        return _error_response(
            500, "INSPECTION_FETCH_FAILED", "Unable to load inspection details right now."
        )
    return _json_no_store({"success": True, "inspection": inspection}, status=200)


@bp.post("/api/engineer/inspections/<inspection_id>/photos")
@require_engineer_auth
def upload_inspection_photos(inspection_id: str):
    auth_engineer = g.engineer_auth["engineer"]
    files = request.files.getlist("photographs")
    if not files:
        files = request.files.getlist("photos")
    try:
        inspection = _service().upload_photos(auth_engineer, inspection_id, files)
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error uploading inspection photos")
        return _error_response(
            500, "PHOTO_UPLOAD_FAILED", "Unable to upload photographs right now. Please try again."
        )
    return _json_no_store({"success": True, "inspection": inspection}, status=200)


@bp.put("/api/engineer/inspections/<inspection_id>/photos/<photo_id>")
@require_engineer_auth
def replace_inspection_photo(inspection_id: str, photo_id: str):
    auth_engineer = g.engineer_auth["engineer"]
    file_storage = request.files.get("photograph") or request.files.get("photo")
    try:
        inspection = _service().replace_photo(
            auth_engineer, inspection_id, photo_id, file_storage
        )
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error replacing inspection photo")
        return _error_response(
            500, "PHOTO_REPLACE_FAILED", "Unable to replace the photograph right now."
        )
    return _json_no_store({"success": True, "inspection": inspection}, status=200)


@bp.delete("/api/engineer/inspections/<inspection_id>/photos/<photo_id>")
@require_engineer_auth
def delete_inspection_photo(inspection_id: str, photo_id: str):
    auth_engineer = g.engineer_auth["engineer"]
    try:
        inspection = _service().delete_photo(auth_engineer, inspection_id, photo_id)
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error deleting inspection photo")
        return _error_response(
            500, "PHOTO_DELETE_FAILED", "Unable to remove the photograph right now."
        )
    return _json_no_store({"success": True, "inspection": inspection}, status=200)


@bp.get("/api/engineer/inspections/<inspection_id>/photos/<photo_id>")
@require_engineer_auth
def serve_engineer_inspection_photo(inspection_id: str, photo_id: str):
    auth_engineer = g.engineer_auth["engineer"]
    try:
        disk_path, mime_type, original_filename = _service().get_engineer_photo_file(
            auth_engineer, inspection_id, photo_id
        )
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error reading inspection photo")
        return _error_response(
            500, "PHOTO_READ_FAILED", "Unable to retrieve photograph right now."
        )
    response = send_file(
        disk_path,
        mimetype=mime_type,
        as_attachment=False,
        download_name=original_filename,
    )
    response.headers["Cache-Control"] = "private, no-store"
    return response


@bp.post("/api/engineer/inspections/<inspection_id>/submit")
@require_engineer_auth
def submit_inspection(inspection_id: str):
    auth_engineer = g.engineer_auth["engineer"]
    payload = request.get_json(silent=True)
    if payload is not None and not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid inspection submission payload.")
    try:
        inspection = _service().submit_inspection(auth_engineer, inspection_id, payload)
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error submitting inspection %s", inspection_id)
        return _error_response(
            500,
            "INSPECTION_SUBMIT_FAILED",
            "Unable to submit the inspection right now. Please try again.",
        )
    return _json_no_store({"success": True, "inspection": inspection}, status=200)


@bp.get("/api/admin/inspections")
@require_admin_auth
def list_department_submitted_inspections():
    auth_user = g.admin_auth["user"]
    try:
        inspections = _service().list_department_submitted_inspections(auth_user)
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error listing admin inspections")
        return _error_response(
            500, "INSPECTION_LIST_FAILED", "Unable to load submitted inspections right now."
        )
    return _json_no_store({"success": True, "inspections": inspections}, status=200)


@bp.get("/api/admin/inspections/<inspection_id>")
@require_admin_auth
def get_admin_inspection(inspection_id: str):
    auth_user = g.admin_auth["user"]
    try:
        inspection = _service().get_admin_inspection(auth_user, inspection_id)
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error loading admin inspection %s", inspection_id)
        return _error_response(
            500, "INSPECTION_FETCH_FAILED", "Unable to load inspection details right now."
        )
    return _json_no_store({"success": True, "inspection": inspection}, status=200)


@bp.get("/api/admin/inspections/<inspection_id>/photos/<photo_id>")
@require_admin_auth
def serve_admin_inspection_photo(inspection_id: str, photo_id: str):
    auth_user = g.admin_auth["user"]
    try:
        disk_path, mime_type, original_filename = _service().get_admin_photo_file(
            auth_user, inspection_id, photo_id
        )
    except InspectionError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error reading admin inspection photo")
        return _error_response(
            500, "PHOTO_READ_FAILED", "Unable to retrieve photograph right now."
        )
    response = send_file(
        disk_path,
        mimetype=mime_type,
        as_attachment=False,
        download_name=original_filename,
    )
    response.headers["Cache-Control"] = "private, no-store"
    return response
