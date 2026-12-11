"""
Citizen Complaint, Attachment, History, Comment & Notification endpoints:
  - POST /api/citizen/complaints
  - GET  /api/citizen/complaints
  - GET  /api/citizen/complaints/<report_id>
  - POST /api/citizen/complaints/<report_id>/attachments
  - GET  /api/citizen/complaints/<report_id>/attachments/<attachment_id>
  - GET  /api/citizen/complaints/<report_id>/history
  - GET  /api/citizen/complaints/<report_id>/comments
  - POST /api/citizen/complaints/<report_id>/comments
  - GET  /api/citizen/notifications
  - POST /api/citizen/notifications/<notification_id>/read
  - POST /api/citizen/notifications/read-all
"""

from flask import Blueprint, current_app, g, jsonify, request, send_file

from ..services.citizen_service import CitizenServiceError
from ..utils.session_manager import require_citizen_auth

bp = Blueprint("citizen", __name__)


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
    return current_app.extensions["srams"]["citizen_complaints"]


@bp.post("/api/citizen/complaints")
@require_citizen_auth
def submit_citizen_complaint():
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    if request.content_type and "multipart/form-data" in request.content_type:
        payload = request.form.to_dict()
        files = request.files.getlist("photographs") or request.files.getlist("attachments")
        if not files and request.files.get("image"):
            files = [request.files.get("image")]
    else:
        payload = request.get_json(silent=True) or {}
        files = []

    try:
        complaint = _service().submit_complaint(citizen_id, payload, files=files)
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error submitting citizen complaint")
        return _error_response(
            500, "COMPLAINT_SUBMIT_FAILED", "Unable to submit your complaint right now."
        )
    return _json_no_store({"success": True, "complaint": complaint}, 201)


@bp.get("/api/citizen/complaints")
@require_citizen_auth
def list_citizen_complaints():
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    status_filter = request.args.get("status")
    try:
        items = _service().list_complaints(citizen_id, status_filter=status_filter)
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, "complaints": items}, 200)


@bp.get("/api/citizen/complaints/<report_id>")
@require_citizen_auth
def get_citizen_complaint_detail(report_id: str):
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    try:
        complaint = _service().get_complaint_detail(citizen_id, report_id)
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, "complaint": complaint}, 200)


@bp.post("/api/citizen/complaints/<report_id>/attachments")
@require_citizen_auth
def upload_complaint_attachments(report_id: str):
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    files = request.files.getlist("attachments") or request.files.getlist("photographs")
    try:
        complaint = _service().upload_attachments(citizen_id, report_id, files)
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, "complaint": complaint}, 200)


@bp.get("/api/citizen/complaints/<report_id>/attachments/<attachment_id>")
@require_citizen_auth
def serve_complaint_attachment(report_id: str, attachment_id: str):
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    try:
        disk_path, mime_type, original_name = _service().get_attachment_file(
            citizen_id, report_id, attachment_id
        )
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    resp = send_file(disk_path, mimetype=mime_type, as_attachment=False, download_name=original_name)
    resp.headers["Cache-Control"] = "private, no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@bp.get("/api/citizen/complaints/<report_id>/history")
@require_citizen_auth
def get_complaint_history(report_id: str):
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    try:
        complaint = _service().get_complaint_detail(citizen_id, report_id)
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, "history": complaint.get("status_history", [])}, 200)


@bp.get("/api/citizen/complaints/<report_id>/comments")
@require_citizen_auth
def get_complaint_comments(report_id: str):
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    try:
        complaint = _service().get_complaint_detail(citizen_id, report_id)
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, "comments": complaint.get("comments", [])}, 200)


@bp.post("/api/citizen/complaints/<report_id>/comments")
@require_citizen_auth
def post_complaint_comment(report_id: str):
    citizen = g.citizen_auth["citizen"]
    payload = request.get_json(silent=True) or {}
    try:
        comment = _service().add_comment(
            citizen["citizen_id"], citizen["full_name"], report_id, payload
        )
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, "comment": comment}, 201)


@bp.get("/api/citizen/notifications")
@require_citizen_auth
def list_citizen_notifications():
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    try:
        result = _service().list_notifications(citizen_id)
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, **result}, 200)


@bp.post("/api/citizen/notifications/<notification_id>/read")
@require_citizen_auth
def mark_citizen_notification_read(notification_id: str):
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    try:
        note = _service().mark_notification_read(citizen_id, notification_id)
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, "notification": note}, 200)


@bp.post("/api/citizen/notifications/read-all")
@require_citizen_auth
def mark_all_citizen_notifications_read():
    citizen_id = g.citizen_auth["citizen"]["citizen_id"]
    try:
        updated = _service().mark_all_notifications_read(citizen_id)
    except CitizenServiceError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    return _json_no_store({"success": True, "updated_count": updated}, 200)
