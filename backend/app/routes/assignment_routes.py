"""
Protected Administration & Engineer Inspection Assignment, Road Lookup, and Notification endpoints.
"""

from flask import Blueprint, current_app, g, jsonify, request

from ..services.assignment_service import AssignmentError
from ..services.notification_service import (
    NotificationError,
    RECIPIENT_ADMIN,
    RECIPIENT_ENGINEER,
)
from ..utils.session_manager import require_admin_auth, require_engineer_auth

bp = Blueprint("assignments", __name__)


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


def _assignments():
    return current_app.extensions["srams"]["assignments"]


def _notifications():
    return current_app.extensions["srams"]["notifications"]


def _road_lookup():
    return current_app.extensions["srams"]["road_lookup"]


# ---------------------------------------------------------------------------
# Road Lookup (GIS Adapter)
# ---------------------------------------------------------------------------


@bp.get("/api/admin/roads/lookup")
@require_admin_auth
def lookup_road_by_id():
    road_id = request.args.get("road_id", "").strip()
    db = current_app.extensions["srams"]["database"]
    if db.is_configured and road_id:
        from sqlalchemy import or_, select
        from ..models import Department
        from ..models.gis import RoadSegment
        from ..services.auth_service import resolve_department_gis_scope

        auth_user = g.admin_auth["user"]
        with db.session() as session:
            dept = session.execute(
                select(Department).where(Department.department_id == auth_user["department_id"])
            ).scalar_one_or_none()
            gis_scope = resolve_department_gis_scope(session, dept) if dept else {}
            allowed_ids = [str(r) for r in (gis_scope.get("authorized_region_ids") or []) if r]
            if allowed_ids:
                seg = session.execute(
                    select(RoadSegment).where(
                        RoadSegment.active.is_(True),
                        or_(
                            RoadSegment.segment_key == road_id,
                            RoadSegment.road_ref == road_id,
                            RoadSegment.segment_id == road_id,
                        ),
                        or_(
                            RoadSegment.country_region_id.in_(allowed_ids),
                            RoadSegment.state_region_id.in_(allowed_ids),
                            RoadSegment.district_region_id.in_(allowed_ids),
                            RoadSegment.subdistrict_region_id.in_(allowed_ids),
                            RoadSegment.municipality_region_id.in_(allowed_ids),
                        ),
                    )
                ).scalar_one_or_none()
                if seg is not None:
                    return _json_no_store(
                        {
                            "success": True,
                            "available": True,
                            "found": True,
                            "source": "gis",
                            "segment_id": str(seg.segment_id),
                            "location": seg.road_name or seg.road_ref or seg.segment_key,
                            "condition": seg.condition,
                            "maintenance_priority": seg.maintenance_priority,
                        },
                        status=200,
                    )
            return _json_no_store(
                {"success": True, "available": True, "found": False, "source": "manual"},
                status=200,
            )

    result = _road_lookup().lookup_road(road_id)
    return _json_no_store({"success": True, **result}, status=200)


# ---------------------------------------------------------------------------
# Administration Inspection Assignments
# ---------------------------------------------------------------------------


@bp.post("/api/admin/inspections/assignments")
@require_admin_auth
def create_admin_assignment():
    auth_user = g.admin_auth["user"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid assignment creation request.")
    try:
        assignment = _assignments().create_assignment(auth_user, payload)
    except AssignmentError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error creating inspection assignment")
        return _error_response(
            500,
            "ASSIGNMENT_CREATE_FAILED",
            "Unable to schedule the inspection right now. Please try again.",
        )
    return _json_no_store(
        {
            "success": True,
            "message": "Inspection scheduled successfully.",
            "assignment": assignment,
        },
        status=201,
    )


@bp.get("/api/admin/inspections/assignments")
@require_admin_auth
def list_admin_assignments():
    auth_user = g.admin_auth["user"]
    search = request.args.get("search", "")
    status_filter = request.args.get("status", "")
    deadline_status = request.args.get("deadline_status", "")
    engineer_id = request.args.get("engineer_id", "")
    sort_dir = request.args.get("sort", "asc")
    try:
        page = int(request.args.get("page", "1"))
        page_size = int(request.args.get("page_size", "20"))
    except ValueError:
        page, page_size = 1, 20

    try:
        data = _assignments().list_admin_assignments(
            auth_user,
            search=search,
            status_filter=status_filter,
            deadline_status_filter=deadline_status,
            engineer_id=engineer_id,
            sort_dir=sort_dir,
            page=page,
            page_size=page_size,
        )
    except AssignmentError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error listing admin assignments")
        return _error_response(
            500,
            "ASSIGNMENT_LIST_FAILED",
            "Unable to load scheduled inspections right now.",
        )
    return _json_no_store({"success": True, **data}, status=200)


@bp.get("/api/admin/inspections/assignments/<assignment_id>")
@require_admin_auth
def get_admin_assignment(assignment_id: str):
    auth_user = g.admin_auth["user"]
    try:
        assignment = _assignments().get_admin_assignment(auth_user, assignment_id)
    except AssignmentError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error fetching admin assignment %s", assignment_id)
        return _error_response(
            500, "ASSIGNMENT_FETCH_FAILED", "Unable to load assignment details right now."
        )
    return _json_no_store({"success": True, "assignment": assignment}, status=200)


@bp.patch("/api/admin/inspections/assignments/<assignment_id>")
@require_admin_auth
def update_admin_assignment(assignment_id: str):
    auth_user = g.admin_auth["user"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid assignment update request.")
    try:
        assignment = _assignments().update_admin_assignment(auth_user, assignment_id, payload)
    except AssignmentError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error updating admin assignment %s", assignment_id)
        return _error_response(
            500,
            "ASSIGNMENT_UPDATE_FAILED",
            "Unable to update the assignment right now. Please try again.",
        )
    return _json_no_store(
        {
            "success": True,
            "message": "Assignment updated successfully.",
            "assignment": assignment,
        },
        status=200,
    )


# ---------------------------------------------------------------------------
# Administration Notifications
# ---------------------------------------------------------------------------


@bp.get("/api/admin/notifications")
@require_admin_auth
def list_admin_notifications():
    auth_user = g.admin_auth["user"]
    try:
        data = _notifications().list_notifications(RECIPIENT_ADMIN, auth_user)
    except NotificationError as exc:
        return _error_response(exc.status, exc.code, exc.message)
    except Exception:
        current_app.logger.exception("Unexpected error listing admin notifications")
        return _error_response(
            500, "NOTIFICATION_LIST_FAILED", "Unable to load notifications right now."
        )
    return _json_no_store({"success": True, **data}, status=200)


@bp.patch("/api/admin/notifications/<notification_id>/read")
@require_admin_auth
def mark_admin_notification_read(notification_id: str):
    auth_user = g.admin_auth["user"]
    try:
        notification = _notifications().mark_read(RECIPIENT_ADMIN, auth_user, notification_id)
    except NotificationError as exc:
        return _error_response(exc.status, exc.code, exc.message)
    except Exception:
        current_app.logger.exception("Unexpected error marking admin notification read")
        return _error_response(500, "NOTIFICATION_UPDATE_FAILED", "Unable to update notification.")
    return _json_no_store({"success": True, "notification": notification}, status=200)


@bp.patch("/api/admin/notifications/read-all")
@require_admin_auth
def mark_all_admin_notifications_read():
    auth_user = g.admin_auth["user"]
    try:
        updated = _notifications().mark_all_read(RECIPIENT_ADMIN, auth_user)
    except NotificationError as exc:
        return _error_response(exc.status, exc.code, exc.message)
    except Exception:
        current_app.logger.exception("Unexpected error marking all admin notifications read")
        return _error_response(500, "NOTIFICATION_UPDATE_FAILED", "Unable to update notifications.")
    return _json_no_store({"success": True, "updated_count": updated}, status=200)


# ---------------------------------------------------------------------------
# Engineer Inspection Assignments
# ---------------------------------------------------------------------------


@bp.get("/api/engineer/inspections/assignments")
@require_engineer_auth
def list_engineer_assignments():
    auth_engineer = g.engineer_auth["engineer"]
    try:
        assignments = _assignments().list_engineer_assignments(auth_engineer)
    except AssignmentError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error listing engineer assignments")
        return _error_response(
            500, "ASSIGNMENT_LIST_FAILED", "Unable to load your assignments right now."
        )
    return _json_no_store({"success": True, "assignments": assignments}, status=200)


@bp.get("/api/engineer/inspections/assignments/department-engineers")
@require_engineer_auth
def list_department_peer_engineers():
    auth_engineer = g.engineer_auth["engineer"]
    try:
        engineers = _assignments().list_department_peer_engineers(auth_engineer)
    except AssignmentError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error listing peer engineers")
        return _error_response(
            500, "ENGINEER_LIST_FAILED", "Unable to load department engineers right now."
        )
    return _json_no_store({"success": True, "engineers": engineers}, status=200)


@bp.get("/api/engineer/inspections/assignments/<assignment_id>")
@require_engineer_auth
def get_engineer_assignment(assignment_id: str):
    auth_engineer = g.engineer_auth["engineer"]
    try:
        assignment = _assignments().get_engineer_assignment(auth_engineer, assignment_id)
    except AssignmentError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error fetching engineer assignment %s", assignment_id)
        return _error_response(
            500, "ASSIGNMENT_FETCH_FAILED", "Unable to load assignment details right now."
        )
    return _json_no_store({"success": True, "assignment": assignment}, status=200)


@bp.patch("/api/engineer/inspections/assignments/<assignment_id>")
@require_engineer_auth
def update_engineer_assignment(assignment_id: str):
    auth_engineer = g.engineer_auth["engineer"]
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error_response(400, "INVALID_REQUEST", "Invalid assignment update request.")
    try:
        assignment = _assignments().update_engineer_assignment(
            auth_engineer, assignment_id, payload
        )
    except AssignmentError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error updating engineer assignment %s", assignment_id)
        return _error_response(
            500,
            "ASSIGNMENT_UPDATE_FAILED",
            "Unable to update the assignment right now. Please try again.",
        )
    return _json_no_store(
        {
            "success": True,
            "message": "Assignment updated successfully.",
            "assignment": assignment,
        },
        status=200,
    )


@bp.post("/api/engineer/inspections/assignments/<assignment_id>/start")
@require_engineer_auth
def start_engineer_assignment(assignment_id: str):
    auth_engineer = g.engineer_auth["engineer"]
    try:
        assignment = _assignments().start_engineer_assignment(auth_engineer, assignment_id)
    except AssignmentError as exc:
        return _error_response(exc.status, exc.code, exc.message, exc.fields)
    except Exception:
        current_app.logger.exception("Unexpected error starting engineer assignment %s", assignment_id)
        return _error_response(
            500, "ASSIGNMENT_START_FAILED", "Unable to start this inspection right now."
        )
    return _json_no_store({"success": True, "assignment": assignment}, status=200)


# ---------------------------------------------------------------------------
# Engineer Notifications
# ---------------------------------------------------------------------------


@bp.get("/api/engineer/notifications")
@require_engineer_auth
def list_engineer_notifications():
    auth_engineer = g.engineer_auth["engineer"]
    try:
        data = _notifications().list_notifications(RECIPIENT_ENGINEER, auth_engineer)
    except NotificationError as exc:
        return _error_response(exc.status, exc.code, exc.message)
    except Exception:
        current_app.logger.exception("Unexpected error listing engineer notifications")
        return _error_response(
            500, "NOTIFICATION_LIST_FAILED", "Unable to load notifications right now."
        )
    return _json_no_store({"success": True, **data}, status=200)


@bp.patch("/api/engineer/notifications/<notification_id>/read")
@require_engineer_auth
def mark_engineer_notification_read(notification_id: str):
    auth_engineer = g.engineer_auth["engineer"]
    try:
        notification = _notifications().mark_read(RECIPIENT_ENGINEER, auth_engineer, notification_id)
    except NotificationError as exc:
        return _error_response(exc.status, exc.code, exc.message)
    except Exception:
        current_app.logger.exception("Unexpected error marking engineer notification read")
        return _error_response(500, "NOTIFICATION_UPDATE_FAILED", "Unable to update notification.")
    return _json_no_store({"success": True, "notification": notification}, status=200)


@bp.patch("/api/engineer/notifications/read-all")
@require_engineer_auth
def mark_all_engineer_notifications_read():
    auth_engineer = g.engineer_auth["engineer"]
    try:
        updated = _notifications().mark_all_read(RECIPIENT_ENGINEER, auth_engineer)
    except NotificationError as exc:
        return _error_response(exc.status, exc.code, exc.message)
    except Exception:
        current_app.logger.exception("Unexpected error marking all engineer notifications read")
        return _error_response(500, "NOTIFICATION_UPDATE_FAILED", "Unable to update notifications.")
    return _json_no_store({"success": True, "updated_count": updated}, status=200)
