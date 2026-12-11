"""
Inspection Assignment Scheduling, Editing, Reassignment, History & Engineer Workflow Service.

Business Rules Enforced:
- Exactly one currently assigned engineer per scheduled assignment.
- Multiple inspection assignments are permitted for the same normalized Road ID (including Pending assignments).
- Administrator and assigned engineer must always belong to the same authenticated department.
- All Administrators of a department (not Primary Admin only) can create and manage assignments.
- Assigned Engineers can view/edit permitted details, reassign within their department, and start inspections.
- Assignments remain `Pending` until final submission of the linked inspection report completes them.
- Independent inspections never complete assignments automatically.
"""

import json
import logging
import math
import uuid
from datetime import datetime
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from shapely import wkt as shapely_wkt
from sqlalchemy import inspect as sa_inspect, or_, select
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import selectinload

from ..database import Database
from ..gis.geometry_utils import point_to_line_distance_m
from ..gis.inspection_location import (
    corridor_in_authorized_regions,
    segment_in_authorized_scope,
    validate_inspection_location,
)
from ..models import (
    ASSIGNMENT_STATUS_COMPLETED,
    ASSIGNMENT_STATUS_PENDING,
    AssignmentActivityHistory,
    Department,
    Engineer,
    Inspection,
    InspectionAssignment,
)
from ..models.gis import (
    AdminRegion,
    RoadCorridor,
    RoadSegment,
    RoadSegmentSource,
    RoadWayMetadata,
    has_road_corridor_schema,
    road_segment_load_options,
    safe_segment_road_id,
)
from .auth_service import resolve_department_gis_scope
from ..utils.validators import normalized_road_key, validate_assignment_payload
from .id_generation_service import (
    IST,
    IdGenerationError,
    build_assignment_id,
    next_assignment_sequence,
)
from .notification_service import NotificationService, RECIPIENT_ENGINEER

logger = logging.getLogger("srams.assignments")

MAX_TRANSACTION_ATTEMPTS = 5
MAX_ID_COLLISION_SKIPS = 50


class AssignmentError(Exception):
    status = 500
    code = "ASSIGNMENT_OPERATION_FAILED"
    message = "Unable to process assignment request right now. Please try again."

    def __init__(self, message: Optional[str] = None, fields: Optional[Dict[str, str]] = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.fields = fields or {}


class AssignmentValidationError(AssignmentError):
    status = 400
    code = "VALIDATION_ERROR"
    message = "Please review the highlighted assignment fields and try again."


class AssignmentUnauthorizedError(AssignmentError):
    status = 401
    code = "UNAUTHORIZED"
    message = "Your session has expired. Please sign in again."


class AssignmentForbiddenError(AssignmentError):
    status = 403
    code = "FORBIDDEN"
    message = "You are not authorized to perform this action."


class AssignmentNotFoundError(AssignmentError):
    status = 404
    code = "NOT_FOUND"
    message = "Inspection assignment was not found."


class AssignmentConflictError(AssignmentError):
    status = 409
    code = "CONFLICT"
    message = "This road already has an active inspection assignment."


class AssignmentUnavailableError(AssignmentError):
    status = 503
    code = "SERVICE_UNAVAILABLE"
    message = "Unable to complete the assignment request right now. Please try again."


class AssignmentSchemaCompatibilityError(AssignmentUnavailableError):
    code = "SCHEMA_COMPATIBILITY_REQUIRED"
    message = "Inspection location schema is not ready. Contact the system administrator."


def compute_deadline_status(
    status: str,
    deadline: datetime,
    completed_at: Optional[datetime],
    now_naive: datetime,
) -> str:
    """
    Authoritative server-side deadline status calculation (IST naive timestamps):
    - Pending & now <= deadline      -> Upcoming
    - Pending & now > deadline       -> Missed
    - Completed & completed <= deadline -> On Time
    - Completed & completed > deadline  -> Missed
    """
    if status == ASSIGNMENT_STATUS_COMPLETED:
        if completed_at is not None and completed_at <= deadline:
            return "On Time"
        return "Missed"
    if now_naive <= deadline:
        return "Upcoming"
    return "Missed"


def _format_display_deadline(dt: datetime) -> str:
    aware = dt.replace(tzinfo=IST) if dt.tzinfo is None else dt.astimezone(IST)
    return aware.strftime("%d %b %Y, %I:%M %p")


class AssignmentService:
    def __init__(
        self,
        database: Database,
        notifications: NotificationService,
        clock: Optional[Callable[[], datetime]] = None,
    ):
        self._db = database
        self._notifications = notifications
        self._clock = clock or (lambda: datetime.now(IST))

    def _now_ist(self) -> datetime:
        current = self._clock()
        if current.tzinfo is None:
            return current.replace(tzinfo=IST)
        return current.astimezone(IST)

    def _now_ist_naive(self) -> datetime:
        return self._now_ist().replace(tzinfo=None)

    def _format_iso(self, dt: Optional[datetime]) -> Optional[str]:
        if dt is None:
            return None
        aware = dt.replace(tzinfo=IST) if dt.tzinfo is None else dt.astimezone(IST)
        return aware.isoformat()

    def _require_admin_context(self, auth_user: Optional[Dict[str, object]]) -> Tuple[str, str, str]:
        if not isinstance(auth_user, dict):
            raise AssignmentUnauthorizedError()
        dept_id = str(auth_user.get("department_id") or "").strip()
        admin_id = str(auth_user.get("administration_id") or "").strip()
        role = str(auth_user.get("role") or "Administrator")
        if not dept_id or not admin_id:
            raise AssignmentUnauthorizedError()
        return dept_id, admin_id, role

    def _require_engineer_context(
        self, auth_engineer: Optional[Dict[str, object]]
    ) -> Tuple[str, str, str]:
        if not isinstance(auth_engineer, dict):
            raise AssignmentUnauthorizedError()
        eng_id = str(auth_engineer.get("engineer_id") or "").strip()
        dept_id = str(auth_engineer.get("department_id") or "").strip()
        eng_name = str(auth_engineer.get("full_name") or eng_id)
        if not eng_id or not dept_id:
            raise AssignmentUnauthorizedError()
        return eng_id, dept_id, eng_name

    def _serialize_history(self, entry: AssignmentActivityHistory) -> Dict[str, object]:
        return {
            "activity_id": entry.activity_id,
            "actor_type": entry.actor_type,
            "actor_id": entry.actor_id,
            "actor_name": entry.actor_name or entry.actor_id,
            "action_type": entry.action_type,
            "summary": entry.summary,
            "old_values": entry.old_values or {},
            "new_values": entry.new_values or {},
            "created_at": self._format_iso(entry.created_at),
            "timestamp": _format_display_deadline(entry.created_at),
        }

    def _serialize_assignment(
        self,
        row: InspectionAssignment,
        engineer_name: str,
        department_name: str,
        now_naive: datetime,
        *,
        active_draft_id: Optional[str] = None,
        linked_report: Optional[Dict[str, object]] = None,
        include_history: bool = False,
    ) -> Dict[str, object]:
        deadline_status = compute_deadline_status(
            row.status, row.deadline, row.completed_at, now_naive
        )
        deadline_aware = (
            row.deadline.replace(tzinfo=IST) if row.deadline.tzinfo is None else row.deadline.astimezone(IST)
        )
        data: Dict[str, object] = {
            "assignment_id": row.assignment_id,
            "department_id": row.department_id,
            "department_name": department_name,
            "road_id": row.road_id,
            "normalized_road_id": row.normalized_road_id,
            "road_name": row.road_name,
            "location": row.location,
            "road_segment_id": row.road_segment_id,
            "latitude": row.latitude,
            "longitude": row.longitude,
            "location_match_status": row.location_match_status,
            "location_source": row.location_source,
            "admin_region_id": row.admin_region_id,
            "admin_region_name": row.admin_region_name,
            "match_distance_m": row.match_distance_m,
            "assigned_engineer_id": row.assigned_engineer_id,
            "assigned_engineer_name": engineer_name,
            "created_by_admin_id": row.created_by_admin_id,
            "deadline": self._format_iso(row.deadline),
            "deadline_input": deadline_aware.strftime("%Y-%m-%dT%H:%M"),
            "deadline_display": _format_display_deadline(row.deadline),
            "status": row.status,
            "deadline_status": deadline_status,
            "started_at": self._format_iso(row.started_at),
            "completed_at": self._format_iso(row.completed_at),
            "completed_report_id": row.completed_report_id,
            "active_draft_id": active_draft_id,
            "created_at": self._format_iso(row.created_at),
            "updated_at": self._format_iso(row.updated_at),
        }
        if linked_report is not None:
            data["linked_report"] = linked_report
        if include_history:
            data["activity_history"] = [
                self._serialize_history(h)
                for h in sorted(row.history, key=lambda x: (x.created_at, x.id), reverse=True)
            ]
        return data

    def _serialize_linked_report(
        self, report: Inspection, engineer_name: str, photo_url_prefix: str
    ) -> Dict[str, object]:
        return {
            "inspection_id": report.inspection_id,
            "status": report.status,
            "engineer_id": report.engineer_id,
            "engineer_name": engineer_name,
            "road_id": report.road_id,
            "road_name": report.road_name,
            "road_location": report.road_location,
            "is_damage_present": report.is_damage_present,
            "damage_types": [d.damage_type for d in report.damage_types],
            "damage_severity": report.damage_severity or "",
            "damage_remarks": report.damage_remarks or "",
            "safety_condition": report.safety_condition or "",
            "safety_hazards": [h.hazard_type for h in report.safety_hazards],
            "safety_remarks": report.safety_remarks or "",
            "proposed_maintenance_action": report.proposed_maintenance_action or "",
            "proposed_maintenance_deadline": (
                report.proposed_maintenance_deadline.isoformat()
                if report.proposed_maintenance_deadline
                else ""
            ),
            "recommended_priority": report.recommended_priority or "",
            "priority_justification": report.priority_justification or "",
            "submitted_at": self._format_iso(report.submitted_at),
            "photo_count": len(report.photographs),
            "photographs": [
                {
                    "photo_id": p.photo_id,
                    "original_filename": p.original_filename,
                    "url": f"{photo_url_prefix}/{report.inspection_id}/photos/{p.photo_id}",
                }
                for p in sorted(report.photographs, key=lambda ph: (ph.display_order, ph.id))
            ],
        }

    def _record_history(
        self,
        asgn: InspectionAssignment,
        *,
        actor_type: str,
        actor_id: str,
        actor_name: Optional[str],
        action_type: str,
        summary: str,
        old_values: Optional[dict],
        new_values: Optional[dict],
        created_at: datetime,
    ) -> None:
        asgn.history.append(
            AssignmentActivityHistory(
                activity_id=str(uuid.uuid4()),
                assignment_id=asgn.assignment_id,
                actor_type=actor_type,
                actor_id=actor_id,
                actor_name=actor_name,
                action_type=action_type,
                summary=summary[:255],
                old_values=old_values,
                new_values=new_values,
                created_at=created_at,
            )
        )

    def _resolve_department_engineer(
        self, session, department_id: str, engineer_id: str
    ) -> Engineer:
        eng = session.execute(
            select(Engineer).where(Engineer.engineer_id == engineer_id)
        ).scalar_one_or_none()
        if eng is None or eng.department_id != department_id:
            raise AssignmentValidationError(
                "Selected engineer does not belong to your department.",
                fields={
                    "assigned_engineer_id": "Select a registered Civil Engineer from your department."
                },
            )
        if eng.status != "ACTIVE":
            raise AssignmentValidationError(
                "Selected engineer account is not active.",
                fields={"assigned_engineer_id": "Select an active Civil Engineer."},
            )
        return eng

    def _assert_no_duplicate_active_road(
        self,
        session,
        normalized_road_key_val: str,
        *,
        exclude_assignment_id: Optional[str] = None,
    ) -> None:
        stmt = select(InspectionAssignment.assignment_id).where(
            InspectionAssignment.active_road_key == normalized_road_key_val
        )
        if exclude_assignment_id:
            stmt = stmt.where(InspectionAssignment.assignment_id != exclude_assignment_id)
        existing = session.execute(stmt.with_for_update()).first()
        if existing is not None:
            raise AssignmentConflictError(
                "This road already has an active inspection assignment.",
                fields={"road_id": "An active inspection assignment already exists for this Road ID."},
            )

    def create_assignment(
        self, auth_user: Dict[str, object], payload: dict
    ) -> Dict[str, object]:
        department_id, admin_id, admin_role = self._require_admin_context(auth_user)
        now_ist = self._now_ist()
        now_naive = now_ist.replace(tzinfo=None)

        clean, errors = validate_assignment_payload(
            payload, now_ist, IST, is_create=True, require_future_deadline=True, is_admin=True
        )
        if errors:
            raise AssignmentValidationError(fields=errors)

        for attempt in range(MAX_TRANSACTION_ATTEMPTS):
            try:
                with self._db.session() as session, session.begin():
                    dept = session.execute(
                        select(Department).where(Department.department_id == department_id)
                    ).scalar_one_or_none()
                    if dept is None:
                        raise AssignmentUnauthorizedError()

                    has_location = (
                        clean.get("latitude") is not None
                        or clean.get("longitude") is not None
                        or clean.get("road_segment_id") is not None
                    )
                    if has_location:
                        self._require_location_schema(session)
                        try:
                            verified_location = validate_inspection_location(session, dept, clean)
                            clean.update(verified_location)
                            verified_road_id = verified_location.get("road_id")
                            clean["road_id"] = verified_road_id
                            clean["normalized_road_id"] = (
                                normalized_road_key(str(verified_road_id)) if verified_road_id else None
                            )
                        except ValueError as exc:
                            msg = str(exc)
                            err_fields = {"road_segment_id": msg}
                            if "road id" in msg.lower() or "corridor" in msg.lower():
                                err_fields["road_id"] = msg
                            raise AssignmentValidationError(msg, fields=err_fields) from exc

                    eng = self._resolve_department_engineer(
                        session, department_id, str(clean["assigned_engineer_id"])
                    )

                    assignment_id = ""
                    for _ in range(MAX_ID_COLLISION_SKIPS):
                        seq = next_assignment_sequence(session, department_id)
                        candidate = build_assignment_id(dept.state_code, seq, now=now_ist)
                        exists = session.execute(
                            select(InspectionAssignment.id).where(
                                InspectionAssignment.assignment_id == candidate
                            )
                        ).first()
                        if exists is None:
                            assignment_id = candidate
                            break
                    if not assignment_id:
                        raise AssignmentUnavailableError("Unable to generate a unique Assignment ID.")

                    record = InspectionAssignment(
                        assignment_id=assignment_id,
                        department_id=department_id,
                        road_id=clean.get("road_id"),
                        normalized_road_id=clean.get("normalized_road_id"),
                        road_name=str(clean["road_name"]),
                        location=str(clean["location"]),
                        road_segment_id=clean.get("road_segment_id"),
                        latitude=clean.get("latitude"),
                        longitude=clean.get("longitude"),
                        location_match_status=clean.get("location_match_status"),
                        location_source=clean.get("location_source"),
                        admin_region_id=clean.get("admin_region_id"),
                        admin_region_name=clean.get("admin_region_name"),
                        match_distance_m=clean.get("match_distance_m"),
                        assigned_engineer_id=eng.engineer_id,
                        created_by_admin_id=admin_id,
                        deadline=clean["deadline"],
                        status=ASSIGNMENT_STATUS_PENDING,
                        active_road_key=None,
                        created_at=now_naive,
                        updated_at=now_naive,
                    )
                    session.add(record)
                    session.flush()

                    self._record_history(
                        record,
                        actor_type="ADMIN",
                        actor_id=admin_id,
                        actor_name=admin_role,
                        action_type="CREATED",
                        summary=f"Scheduled inspection {assignment_id} assigned to {eng.full_name} ({eng.engineer_id}).",
                        old_values=None,
                        new_values={
                            "manual_pin_confirmed": record.location_match_status == "unmatched",
                            "location_match_status": record.location_match_status,
                            "location_source": record.location_source,
                            "road_id": record.road_id,
                            "road_segment_id": record.road_segment_id,
                            "latitude": record.latitude,
                            "longitude": record.longitude,
                            "admin_region_id": record.admin_region_id,
                            "admin_region_name": record.admin_region_name,
                            "match_distance_m": record.match_distance_m,
                            "road_name": record.road_name,
                            "location": record.location,
                            "assigned_engineer_id": eng.engineer_id,
                            "assigned_engineer_name": eng.full_name,
                            "deadline": self._format_iso(record.deadline),
                        },
                        created_at=now_naive,
                    )

                    self._notifications.add_notification(
                        session,
                        department_id=department_id,
                        recipient_type=RECIPIENT_ENGINEER,
                        recipient_id=eng.engineer_id,
                        assignment_id=assignment_id,
                        notification_type="ASSIGNMENT_CREATED",
                        title="New Inspection Assigned",
                        message=(
                            f"An inspection has been assigned to you. "
                            f"{f'Road ID: {record.road_id} ' if record.road_id else 'Location: manual pin (unmatched) ' }"
                            f"({record.road_name}). Deadline: {_format_display_deadline(record.deadline)}."
                        ),
                        action_url=f"/engineer/inspections?assignment={assignment_id}",
                    )
                    session.flush()

                    logger.info(
                        "Scheduled inspection %s created by %s for engineer %s (dept=%s)",
                        assignment_id,
                        admin_id,
                        eng.engineer_id,
                        department_id,
                    )
                    return self._serialize_assignment(
                        record, eng.full_name, dept.department_name, now_naive
                    )
            except AssignmentError:
                raise
            except IdGenerationError as exc:
                logger.exception("Assignment ID generation error")
                raise AssignmentUnavailableError() from exc
            except IntegrityError as exc:
                orig_msg = str(getattr(exc, "orig", exc)).lower()
                if "active_road_key" in orig_msg or "uq_assignments_active_road_key" in orig_msg:
                    raise AssignmentConflictError(
                        "This road already has an active inspection assignment.",
                        fields={"road_id": "An active inspection assignment already exists for this Road ID."},
                    ) from exc
                if attempt < MAX_TRANSACTION_ATTEMPTS - 1:
                    logger.warning("Retrying assignment create after integrity conflict")
                    continue
                logger.exception("Assignment creation integrity error")
                raise AssignmentConflictError("Unable to create assignment due to a conflict.") from exc
            except OperationalError as exc:
                if attempt < MAX_TRANSACTION_ATTEMPTS - 1:
                    continue
                logger.exception("Operational error creating assignment")
                raise AssignmentUnavailableError() from exc
            except SQLAlchemyError as exc:
                logger.exception("Database error creating assignment")
                raise AssignmentUnavailableError() from exc

        raise AssignmentUnavailableError()

    def list_admin_assignments(
        self,
        auth_user: Dict[str, object],
        *,
        search: str = "",
        status_filter: str = "",
        deadline_status_filter: str = "",
        engineer_id: str = "",
        sort_dir: str = "asc",
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, object]:
        department_id, _, _ = self._require_admin_context(auth_user)
        now_naive = self._now_ist_naive()

        clean_search = search.strip().lower()
        clean_status = status_filter.strip()
        clean_deadline_status = deadline_status_filter.strip()
        clean_eng = engineer_id.strip().upper()
        page = max(1, page)
        page_size = min(100, max(1, page_size))

        try:
            with self._db.session() as session:
                stmt = (
                    select(InspectionAssignment, Engineer.full_name, Department.department_name)
                    .join(Engineer, Engineer.engineer_id == InspectionAssignment.assigned_engineer_id)
                    .join(Department, Department.department_id == InspectionAssignment.department_id)
                    .where(InspectionAssignment.department_id == department_id)
                )
                if clean_status in {ASSIGNMENT_STATUS_PENDING, ASSIGNMENT_STATUS_COMPLETED}:
                    stmt = stmt.where(InspectionAssignment.status == clean_status)
                if clean_eng:
                    stmt = stmt.where(InspectionAssignment.assigned_engineer_id == clean_eng)
                if clean_search:
                    like_pat = f"%{clean_search}%"
                    stmt = stmt.where(
                        or_(
                            InspectionAssignment.road_id.ilike(like_pat),
                            InspectionAssignment.road_name.ilike(like_pat),
                            InspectionAssignment.location.ilike(like_pat),
                            InspectionAssignment.assignment_id.ilike(like_pat),
                        )
                    )

                order_expr = (
                    InspectionAssignment.deadline.desc()
                    if sort_dir.lower() == "desc"
                    else InspectionAssignment.deadline.asc()
                )
                rows = session.execute(
                    stmt.order_by(order_expr, InspectionAssignment.id.desc())
                ).all()

                serialized = [
                    self._serialize_assignment(row, eng_name, dept_name, now_naive)
                    for row, eng_name, dept_name in rows
                ]
                if clean_deadline_status in {"Upcoming", "On Time", "Missed"}:
                    serialized = [
                        item for item in serialized if item["deadline_status"] == clean_deadline_status
                    ]

                total = len(serialized)
                start_idx = (page - 1) * page_size
                paged = serialized[start_idx : start_idx + page_size]

                return {
                    "assignments": paged,
                    "total": total,
                    "page": page,
                    "page_size": page_size,
                    "total_pages": max(1, (total + page_size - 1) // page_size),
                }
        except AssignmentError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Failed to list department assignments (dept=%s)", department_id)
            raise AssignmentUnavailableError() from exc

    @staticmethod
    def _require_location_schema(session) -> None:
        """Fail closed when map-location fields/nullability are not present in this DB."""
        try:
            inspector = sa_inspect(session.get_bind())
            columns = {col["name"]: col for col in inspector.get_columns("inspection_assignments")}
        except Exception as exc:
            raise AssignmentSchemaCompatibilityError() from exc
        required = {
            "road_segment_id", "latitude", "longitude", "location_match_status",
            "location_source", "admin_region_id", "admin_region_name", "match_distance_m",
        }
        if not required.issubset(columns) or columns.get("road_id", {}).get("nullable") is not True:
            raise AssignmentSchemaCompatibilityError()

    def _load_assignment_detail(
        self,
        session,
        assignment_id: str,
        now_naive: datetime,
        *,
        photo_url_prefix: str,
    ) -> Tuple[InspectionAssignment, str, str, Optional[Dict[str, object]], Optional[str]]:
        row = session.execute(
            select(InspectionAssignment, Engineer.full_name, Department.department_name)
            .join(Engineer, Engineer.engineer_id == InspectionAssignment.assigned_engineer_id)
            .join(Department, Department.department_id == InspectionAssignment.department_id)
            .options(selectinload(InspectionAssignment.history))
            .where(InspectionAssignment.assignment_id == assignment_id)
        ).first()
        if row is None:
            raise AssignmentNotFoundError()
        asgn, eng_name, dept_name = row

        linked_report = None
        if asgn.completed_report_id:
            rep_row = session.execute(
                select(Inspection, Engineer.full_name)
                .join(Engineer, Engineer.engineer_id == Inspection.engineer_id)
                .options(
                    selectinload(Inspection.damage_types),
                    selectinload(Inspection.safety_hazards),
                    selectinload(Inspection.photographs),
                )
                .where(Inspection.inspection_id == asgn.completed_report_id)
            ).first()
            if rep_row is not None:
                rep, rep_eng_name = rep_row
                linked_report = self._serialize_linked_report(rep, rep_eng_name, photo_url_prefix)

        active_draft_row = session.execute(
            select(Inspection.inspection_id)
            .where(
                Inspection.assignment_id == asgn.assignment_id,
                Inspection.engineer_id == asgn.assigned_engineer_id,
                Inspection.status == "DRAFT",
            )
            .order_by(Inspection.updated_at.desc(), Inspection.id.desc())
        ).first()
        active_draft_id = active_draft_row[0] if active_draft_row else None

        return asgn, eng_name, dept_name, linked_report, active_draft_id

    def get_admin_assignment(
        self, auth_user: Dict[str, object], assignment_id: str
    ) -> Dict[str, object]:
        department_id, _, _ = self._require_admin_context(auth_user)
        clean_id = (assignment_id or "").strip().upper()
        now_naive = self._now_ist_naive()

        try:
            with self._db.session() as session:
                asgn, eng_name, dept_name, linked_report, active_draft_id = (
                    self._load_assignment_detail(
                        session,
                        clean_id,
                        now_naive,
                        photo_url_prefix="/api/admin/inspections",
                    )
                )
                if asgn.department_id != department_id:
                    raise AssignmentForbiddenError()
                return self._serialize_assignment(
                    asgn,
                    eng_name,
                    dept_name,
                    now_naive,
                    active_draft_id=active_draft_id,
                    linked_report=linked_report,
                    include_history=True,
                )
        except AssignmentError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Error loading admin assignment (%s)", clean_id)
            raise AssignmentUnavailableError() from exc

    def _apply_assignment_update(
        self,
        session,
        asgn: InspectionAssignment,
        dept_name: str,
        clean: Dict[str, object],
        *,
        actor_type: str,
        actor_id: str,
        actor_name: str,
        now_naive: datetime,
    ) -> Dict[str, object]:
        is_completed = asgn.status == ASSIGNMENT_STATUS_COMPLETED
        if is_completed:
            correction_reason = str(clean.get("correction_reason") or "").strip()
            if actor_type != "ADMIN" or not correction_reason:
                raise AssignmentConflictError(
                    "Completed assignments are read-only and cannot be modified."
                )

        old_values: Dict[str, object] = {}
        new_values: Dict[str, object] = {}

        if "road_id" in clean and clean["road_id"] != asgn.road_id:
            next_road_key = clean.get("normalized_road_id")
            old_values["road_id"] = asgn.road_id
            new_values["road_id"] = clean["road_id"]
            asgn.road_id = str(clean["road_id"]) if clean["road_id"] else None
            asgn.normalized_road_id = str(next_road_key) if next_road_key else None
            asgn.active_road_key = None

        location_fields = (
            "road_segment_id", "latitude", "longitude", "location_match_status",
            "location_source", "admin_region_id", "admin_region_name", "match_distance_m",
        )
        if any(field in clean for field in location_fields):
            if actor_type != "ADMIN" or not str(clean.get("correction_reason") or "").strip():
                raise AssignmentValidationError(
                    "An administrator correction reason is required to change the assigned location.",
                    fields={"correction_reason": "Provide a reason for changing the assigned location."},
                )
            for field in location_fields:
                old_value = getattr(asgn, field)
                if field in clean and clean[field] != old_value:
                    old_values[field] = old_value
                    new_values[field] = clean[field]
                    setattr(asgn, field, clean[field])
            new_values["correction_reason"] = clean.get("correction_reason")
            new_values["manual_pin_confirmed"] = clean.get("location_match_status") == "unmatched"

        if "road_name" in clean and clean["road_name"] != asgn.road_name:
            old_values["road_name"] = asgn.road_name
            new_values["road_name"] = clean["road_name"]
            asgn.road_name = str(clean["road_name"])

        if "location" in clean and clean["location"] != asgn.location:
            old_values["location"] = asgn.location
            new_values["location"] = clean["location"]
            asgn.location = str(clean["location"])

        deadline_changed = False
        if "deadline" in clean and clean["deadline"] != asgn.deadline:
            old_values["deadline"] = self._format_iso(asgn.deadline)
            new_values["deadline"] = self._format_iso(clean["deadline"])
            asgn.deadline = clean["deadline"]
            deadline_changed = True

        prev_engineer_id = asgn.assigned_engineer_id
        prev_engineer = session.execute(
            select(Engineer).where(Engineer.engineer_id == prev_engineer_id)
        ).scalar_one()
        current_engineer = prev_engineer

        reassigned = False
        if (
            "assigned_engineer_id" in clean
            and clean["assigned_engineer_id"] != asgn.assigned_engineer_id
        ):
            if is_completed:
                raise AssignmentConflictError(
                    "Completed assignments cannot be reassigned."
                )
            new_eng = self._resolve_department_engineer(
                session, asgn.department_id, str(clean["assigned_engineer_id"])
            )
            old_values["assigned_engineer_id"] = prev_engineer.engineer_id
            old_values["assigned_engineer_name"] = prev_engineer.full_name
            new_values["assigned_engineer_id"] = new_eng.engineer_id
            new_values["assigned_engineer_name"] = new_eng.full_name
            asgn.assigned_engineer_id = new_eng.engineer_id
            current_engineer = new_eng
            reassigned = True

        if not old_values:
            return self._serialize_assignment(
                asgn,
                current_engineer.full_name,
                dept_name,
                now_naive,
                include_history=True,
            )

        asgn.updated_at = now_naive

        if reassigned:
            action_type = "REASSIGNED"
            summary = (
                f"Reassigned from {prev_engineer.full_name} ({prev_engineer.engineer_id}) "
                f"to {current_engineer.full_name} ({current_engineer.engineer_id})."
            )
        elif deadline_changed and len(old_values) == 1:
            action_type = "DEADLINE_CHANGED"
            summary = f"Inspection deadline updated to {_format_display_deadline(asgn.deadline)}."
        elif is_completed:
            action_type = "ADMIN_CORRECTION"
            new_values["correction_reason"] = clean.get("correction_reason")
            summary = f"Administrative correction recorded: {clean.get('correction_reason')}"
        else:
            action_type = "UPDATED"
            summary = (
                f"Administrator corrected assigned location: {clean.get('correction_reason')}"
                if any(field in old_values for field in location_fields)
                else "Assignment details updated."
            )

        self._record_history(
            asgn,
            actor_type=actor_type,
            actor_id=actor_id,
            actor_name=actor_name,
            action_type=action_type,
            summary=summary,
            old_values=old_values,
            new_values=new_values,
            created_at=now_naive,
        )

        # In-app notifications
        if reassigned:
            self._notifications.add_notification(
                session,
                department_id=asgn.department_id,
                recipient_type=RECIPIENT_ENGINEER,
                recipient_id=current_engineer.engineer_id,
                assignment_id=asgn.assignment_id,
                notification_type="ASSIGNMENT_REASSIGNED",
                title="Inspection Assigned to You",
                message=(
                    f"Road inspection {asgn.assignment_id} (Road ID: {asgn.road_id}, {asgn.road_name}) "
                    f"has been assigned to you. Deadline: {_format_display_deadline(asgn.deadline)}."
                ),
                action_url=f"/engineer/inspections?assignment={asgn.assignment_id}",
            )
            self._notifications.add_notification(
                session,
                department_id=asgn.department_id,
                recipient_type=RECIPIENT_ENGINEER,
                recipient_id=prev_engineer.engineer_id,
                assignment_id=asgn.assignment_id,
                notification_type="ASSIGNMENT_UNASSIGNED",
                title="Inspection Assignment Reassigned",
                message=(
                    f"Road inspection {asgn.assignment_id} (Road ID: {asgn.road_id}) "
                    f"has been reassigned to {current_engineer.full_name} and is no longer assigned to you."
                ),
                action_url="/engineer/inspections",
            )
        elif deadline_changed:
            self._notifications.add_notification(
                session,
                department_id=asgn.department_id,
                recipient_type=RECIPIENT_ENGINEER,
                recipient_id=current_engineer.engineer_id,
                assignment_id=asgn.assignment_id,
                notification_type="ASSIGNMENT_DEADLINE_CHANGED",
                title="Inspection Deadline Updated",
                message=(
                    f"Deadline for inspection {asgn.assignment_id} (Road ID: {asgn.road_id}) "
                    f"was updated to {_format_display_deadline(asgn.deadline)}."
                ),
                action_url=f"/engineer/inspections?assignment={asgn.assignment_id}",
            )
        else:
            self._notifications.add_notification(
                session,
                department_id=asgn.department_id,
                recipient_type=RECIPIENT_ENGINEER,
                recipient_id=current_engineer.engineer_id,
                assignment_id=asgn.assignment_id,
                notification_type="ASSIGNMENT_UPDATED",
                title="Inspection Assignment Updated",
                message=(
                    f"Details for inspection {asgn.assignment_id} (Road ID: {asgn.road_id}, {asgn.road_name}) "
                    "were updated."
                ),
                action_url=f"/engineer/inspections?assignment={asgn.assignment_id}",
            )

        session.flush()
        return self._serialize_assignment(
            asgn,
            current_engineer.full_name,
            dept_name,
            now_naive,
            include_history=True,
        )

    def update_admin_assignment(
        self, auth_user: Dict[str, object], assignment_id: str, payload: dict
    ) -> Dict[str, object]:
        department_id, admin_id, admin_role = self._require_admin_context(auth_user)
        clean_id = (assignment_id or "").strip().upper()
        now_ist = self._now_ist()
        now_naive = now_ist.replace(tzinfo=None)

        clean, errors = validate_assignment_payload(
            payload, now_ist, IST, is_create=False, require_future_deadline=False, is_admin=True
        )
        if errors:
            raise AssignmentValidationError(fields=errors)

        try:
            with self._db.session() as session, session.begin():
                row = session.execute(
                    select(InspectionAssignment, Department.department_name)
                    .join(Department, Department.department_id == InspectionAssignment.department_id)
                    .options(selectinload(InspectionAssignment.history))
                    .where(InspectionAssignment.assignment_id == clean_id)
                    .with_for_update()
                ).first()
                if row is None:
                    raise AssignmentNotFoundError()
                asgn, dept_name = row
                if asgn.department_id != department_id:
                    raise AssignmentForbiddenError()

                location_fields = {
                    "road_segment_id", "latitude", "longitude", "location_match_status",
                    "location_source", "admin_region_id", "admin_region_name", "match_distance_m",
                }
                if location_fields.intersection(payload):
                    required_location_fields = {"latitude", "longitude", "location_match_status", "location_source", "road_id"}
                    if not required_location_fields.issubset(payload):
                        raise AssignmentValidationError(
                            "A location correction must include the complete target location state."
                        )
                    self._require_location_schema(session)
                    dept = session.execute(
                        select(Department).where(Department.department_id == department_id)
                    ).scalar_one_or_none()
                    if dept is None:
                        raise AssignmentUnauthorizedError()
                    try:
                        clean.update(validate_inspection_location(session, dept, clean))
                    except ValueError as exc:
                        raise AssignmentValidationError(str(exc), fields={"location": str(exc)}) from exc

                return self._apply_assignment_update(
                    session,
                    asgn,
                    dept_name,
                    clean,
                    actor_type="ADMIN",
                    actor_id=admin_id,
                    actor_name=admin_role,
                    now_naive=now_naive,
                )
        except AssignmentError:
            raise
        except IntegrityError as exc:
            orig_msg = str(getattr(exc, "orig", exc)).lower()
            if "active_road_key" in orig_msg or "uq_assignments_active_road_key" in orig_msg:
                raise AssignmentConflictError(
                    "This road already has an active inspection assignment.",
                    fields={"road_id": "An active inspection assignment already exists for this Road ID."},
                ) from exc
            logger.exception("Integrity error updating assignment %s", clean_id)
            raise AssignmentConflictError("Unable to update assignment due to a conflict.") from exc
        except SQLAlchemyError as exc:
            logger.exception("Database error updating assignment %s", clean_id)
            raise AssignmentUnavailableError() from exc

    def list_engineer_assignments(
        self, auth_engineer: Dict[str, object]
    ) -> List[Dict[str, object]]:
        eng_id, dept_id, _ = self._require_engineer_context(auth_engineer)
        now_naive = self._now_ist_naive()

        try:
            with self._db.session() as session:
                rows = session.execute(
                    select(InspectionAssignment, Engineer.full_name, Department.department_name)
                    .join(Engineer, Engineer.engineer_id == InspectionAssignment.assigned_engineer_id)
                    .join(Department, Department.department_id == InspectionAssignment.department_id)
                    .where(
                        InspectionAssignment.department_id == dept_id,
                        InspectionAssignment.assigned_engineer_id == eng_id,
                    )
                    .order_by(InspectionAssignment.deadline.asc(), InspectionAssignment.id.asc())
                ).all()

                draft_map = {
                    asgn_id: insp_id
                    for asgn_id, insp_id in session.execute(
                        select(Inspection.assignment_id, Inspection.inspection_id)
                        .where(
                            Inspection.engineer_id == eng_id,
                            Inspection.department_id == dept_id,
                            Inspection.assignment_id.is_not(None),
                            Inspection.status == "DRAFT",
                        )
                    ).all()
                }

                items = [
                    self._serialize_assignment(
                        asgn,
                        eng_name,
                        dept_name,
                        now_naive,
                        active_draft_id=draft_map.get(asgn.assignment_id),
                    )
                    for asgn, eng_name, dept_name in rows
                ]
                # Pending first (sorted by earliest deadline), Completed afterwards (newest first)
                pending = [i for i in items if i["status"] == ASSIGNMENT_STATUS_PENDING]
                completed = sorted(
                    [i for i in items if i["status"] == ASSIGNMENT_STATUS_COMPLETED],
                    key=lambda x: x.get("completed_at") or "",
                    reverse=True,
                )
                return pending + completed
        except AssignmentError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Failed to list engineer assignments (%s)", eng_id)
            raise AssignmentUnavailableError() from exc

    def get_engineer_assignment(
        self, auth_engineer: Dict[str, object], assignment_id: str
    ) -> Dict[str, object]:
        eng_id, dept_id, _ = self._require_engineer_context(auth_engineer)
        clean_id = (assignment_id or "").strip().upper()
        now_naive = self._now_ist_naive()

        try:
            with self._db.session() as session:
                asgn, eng_name, dept_name, linked_report, active_draft_id = (
                    self._load_assignment_detail(
                        session,
                        clean_id,
                        now_naive,
                        photo_url_prefix="/api/engineer/inspections",
                    )
                )
                if asgn.department_id != dept_id or asgn.assigned_engineer_id != eng_id:
                    raise AssignmentForbiddenError()
                return self._serialize_assignment(
                    asgn,
                    eng_name,
                    dept_name,
                    now_naive,
                    active_draft_id=active_draft_id,
                    linked_report=linked_report,
                    include_history=True,
                )
        except AssignmentError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Error loading engineer assignment %s", clean_id)
            raise AssignmentUnavailableError() from exc

    def update_engineer_assignment(
        self, auth_engineer: Dict[str, object], assignment_id: str, payload: dict
    ) -> Dict[str, object]:
        eng_id, dept_id, eng_name = self._require_engineer_context(auth_engineer)
        clean_id = (assignment_id or "").strip().upper()
        now_ist = self._now_ist()
        now_naive = now_ist.replace(tzinfo=None)

        clean, errors = validate_assignment_payload(
            payload, now_ist, IST, is_create=False, require_future_deadline=False, is_admin=False
        )
        if errors:
            raise AssignmentValidationError(fields=errors)

        try:
            with self._db.session() as session, session.begin():
                row = session.execute(
                    select(InspectionAssignment, Department.department_name)
                    .join(Department, Department.department_id == InspectionAssignment.department_id)
                    .options(selectinload(InspectionAssignment.history))
                    .where(InspectionAssignment.assignment_id == clean_id)
                    .with_for_update()
                ).first()
                if row is None:
                    raise AssignmentNotFoundError()
                asgn, dept_name = row
                if asgn.department_id != dept_id or asgn.assigned_engineer_id != eng_id:
                    raise AssignmentForbiddenError()

                return self._apply_assignment_update(
                    session,
                    asgn,
                    dept_name,
                    clean,
                    actor_type="ENGINEER",
                    actor_id=eng_id,
                    actor_name=eng_name,
                    now_naive=now_naive,
                )
        except AssignmentError:
            raise
        except IntegrityError as exc:
            orig_msg = str(getattr(exc, "orig", exc)).lower()
            if "active_road_key" in orig_msg or "uq_assignments_active_road_key" in orig_msg:
                raise AssignmentConflictError(
                    "This road already has an active inspection assignment.",
                    fields={"road_id": "An active inspection assignment already exists for this Road ID."},
                ) from exc
            raise AssignmentConflictError("Unable to update assignment due to a conflict.") from exc
        except SQLAlchemyError as exc:
            logger.exception("Error updating engineer assignment %s", clean_id)
            raise AssignmentUnavailableError() from exc

    def start_engineer_assignment(
        self, auth_engineer: Dict[str, object], assignment_id: str
    ) -> Dict[str, object]:
        eng_id, dept_id, eng_name = self._require_engineer_context(auth_engineer)
        clean_id = (assignment_id or "").strip().upper()
        now_naive = self._now_ist_naive()

        try:
            with self._db.session() as session, session.begin():
                row = session.execute(
                    select(InspectionAssignment, Department.department_name)
                    .join(Department, Department.department_id == InspectionAssignment.department_id)
                    .options(selectinload(InspectionAssignment.history))
                    .where(InspectionAssignment.assignment_id == clean_id)
                    .with_for_update()
                ).first()
                if row is None:
                    raise AssignmentNotFoundError()
                asgn, dept_name = row
                if asgn.department_id != dept_id or asgn.assigned_engineer_id != eng_id:
                    raise AssignmentForbiddenError()
                if asgn.status != ASSIGNMENT_STATUS_PENDING:
                    raise AssignmentConflictError("This inspection assignment has already been completed.")

                if asgn.started_at is None:
                    asgn.started_at = now_naive
                    asgn.updated_at = now_naive
                    self._record_history(
                        asgn,
                        actor_type="ENGINEER",
                        actor_id=eng_id,
                        actor_name=eng_name,
                        action_type="STARTED",
                        summary=f"Engineer {eng_name} ({eng_id}) started the inspection workflow.",
                        old_values=None,
                        new_values={"started_at": self._format_iso(now_naive)},
                        created_at=now_naive,
                    )

                existing_draft = session.execute(
                    select(Inspection.inspection_id)
                    .where(
                        Inspection.assignment_id == asgn.assignment_id,
                        Inspection.engineer_id == eng_id,
                        Inspection.status == "DRAFT",
                    )
                    .order_by(Inspection.updated_at.desc(), Inspection.id.desc())
                ).first()
                active_draft_id = existing_draft[0] if existing_draft else None

                session.flush()
                return self._serialize_assignment(
                    asgn,
                    eng_name,
                    dept_name,
                    now_naive,
                    active_draft_id=active_draft_id,
                )
        except AssignmentError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Error starting engineer assignment %s", clean_id)
            raise AssignmentUnavailableError() from exc

    def list_department_peer_engineers(
        self, auth_engineer: Dict[str, object]
    ) -> List[Dict[str, object]]:
        _, dept_id, _ = self._require_engineer_context(auth_engineer)
        try:
            with self._db.session() as session:
                rows = session.execute(
                    select(Engineer.engineer_id, Engineer.full_name, Engineer.qualification)
                    .where(
                        Engineer.department_id == dept_id,
                        Engineer.status == "ACTIVE",
                    )
                    .order_by(Engineer.full_name.asc())
                ).all()
                return [
                    {"engineer_id": eid, "full_name": fname, "qualification": qual}
                    for eid, fname, qual in rows
                ]
        except SQLAlchemyError as exc:
            logger.exception("Error listing department peer engineers")
            raise AssignmentUnavailableError() from exc

    @staticmethod
    def _resolve_segment_coordinates(
        seg: RoadSegment,
        preferred_assignment: Optional[InspectionAssignment] = None,
    ) -> Optional[Dict[str, object]]:
        """Resolve valid WGS84 coordinates and location metadata within 35 m of `seg.geometry`."""
        seg_geom = None
        if seg.geometry:
            try:
                seg_geom = shapely_wkt.loads(seg.geometry)
            except Exception:
                seg_geom = None

        if (
            preferred_assignment is not None
            and preferred_assignment.latitude is not None
            and preferred_assignment.longitude is not None
        ):
            try:
                lat = float(preferred_assignment.latitude)
                lon = float(preferred_assignment.longitude)
                if math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180:
                    dist = 0.0
                    valid_dist = True
                    if seg_geom is not None and not seg_geom.is_empty:
                        dist = point_to_line_distance_m(lon, lat, seg_geom)
                        valid_dist = dist <= 35.0
                    if valid_dist:
                        return {
                            "latitude": round(lat, 6),
                            "longitude": round(lon, 6),
                            "match_distance_m": round(float(dist), 2),
                            "location": preferred_assignment.location or "",
                            "admin_region_id": preferred_assignment.admin_region_id,
                            "admin_region_name": preferred_assignment.admin_region_name,
                        }
            except (TypeError, ValueError):
                pass

        lat = None
        lon = None
        if seg_geom is not None and not seg_geom.is_empty:
            try:
                mid = seg_geom.interpolate(0.5, normalized=True)
                lat, lon = float(mid.y), float(mid.x)
            except Exception:
                lat, lon = None, None

        if lat is None or lon is None:
            try:
                lat = (float(seg.min_lat) + float(seg.max_lat)) / 2.0
                lon = (float(seg.min_lon) + float(seg.max_lon)) / 2.0
            except (TypeError, ValueError):
                return None

        if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
            return None

        return {
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "match_distance_m": 0.0,
            "location": "",
            "admin_region_id": None,
            "admin_region_name": None,
        }

    def list_assigned_roads(
        self,
        auth_user: Optional[Dict[str, object]],
        *,
        allowed_region_ids: Optional[Sequence[str]] = None,
        query: str = "",
        limit: int = 200,
    ) -> Dict[str, object]:
        """
        Return distinct valid roads (`RoadCorridor`) that already have department
        inspection assignments, enriched with canonical segments and coordinates.
        """
        if not isinstance(auth_user, dict):
            raise AssignmentUnauthorizedError()
        department_id = str(auth_user.get("department_id") or "").strip()
        if not department_id:
            raise AssignmentUnauthorizedError()

        clean_query = str(query or "").strip().lower()
        safe_limit = min(max(int(limit), 1), 500)

        try:
            with self._db.session() as session:
                cached_tables = getattr(self, "_assigned_roads_tables_cache", None)
                if cached_tables is not None:
                    tables = cached_tables
                else:
                    insp = sa_inspect(session.get_bind())
                    tables = set(insp.get_table_names())
                    if (
                        "inspection_assignments" not in tables
                        or "road_corridors" not in tables
                        or "road_segments" not in tables
                    ):
                        return {"items": [], "total": 0}
                    seg_cols = {
                        str(col.get("name", "")).lower() for col in insp.get_columns("road_segments")
                    }
                    if "road_id" not in seg_cols:
                        return {"items": [], "total": 0}
                    self._assigned_roads_tables_cache = tables

                if allowed_region_ids is None:
                    dept = session.execute(
                        select(Department).where(Department.department_id == department_id)
                    ).scalar_one_or_none()
                    if dept is None:
                        raise AssignmentUnauthorizedError()
                    scope = resolve_department_gis_scope(session, dept)
                    allowed_ids = [str(r) for r in (scope.get("authorized_region_ids") or []) if r]
                else:
                    allowed_ids = [str(r) for r in allowed_region_ids if r]

                if not allowed_ids:
                    return {
                        "items": [],
                        "total": 0,
                        "jurisdiction_unmapped_in_gis": True,
                    }

                assignments = (
                    session.execute(
                        select(InspectionAssignment)
                        .where(InspectionAssignment.department_id == department_id)
                        .order_by(
                            InspectionAssignment.created_at.desc(),
                            InspectionAssignment.id.desc(),
                        )
                    )
                    .scalars()
                    .all()
                )
                if not assignments:
                    return {"items": [], "total": 0}

                direct_road_ids = list(
                    dict.fromkeys(str(a.road_id).strip() for a in assignments if a.road_id and str(a.road_id).strip())
                )
                fallback_seg_ids = list(
                    dict.fromkeys(
                        str(a.road_segment_id).strip()
                        for a in assignments
                        if (not a.road_id or not str(a.road_id).strip())
                        and a.road_segment_id
                        and str(a.road_segment_id).strip()
                    )
                )

                fallback_seg_to_road: Dict[str, str] = {}
                if fallback_seg_ids:
                    for seg_id, seg_road_id in session.execute(
                        select(RoadSegment.segment_id, RoadSegment.road_id).where(
                            RoadSegment.segment_id.in_(fallback_seg_ids),
                            RoadSegment.active.is_(True),
                            RoadSegment.road_id.is_not(None),
                        )
                    ).all():
                        if seg_road_id:
                            fallback_seg_to_road[str(seg_id)] = str(seg_road_id)

                candidate_road_ids = list(
                    dict.fromkeys(direct_road_ids + list(fallback_seg_to_road.values()))
                )
                if not candidate_road_ids:
                    return {"items": [], "total": 0}

                corridors_by_id: Dict[str, RoadCorridor] = {}
                for corridor in (
                    session.execute(
                        select(RoadCorridor).where(
                            RoadCorridor.road_id.in_(candidate_road_ids),
                            RoadCorridor.active.is_(True),
                        )
                    )
                    .scalars()
                    .all()
                ):
                    if corridor_in_authorized_regions(corridor, allowed_ids):
                        corridors_by_id[str(corridor.road_id)] = corridor

                if not corridors_by_id:
                    return {"items": [], "total": 0}

                grouped_assignments: Dict[str, List[InspectionAssignment]] = {}
                for asgn in assignments:
                    raw_rid = str(asgn.road_id or "").strip()
                    resolved_rid = (
                        raw_rid
                        if raw_rid
                        else fallback_seg_to_road.get(str(asgn.road_segment_id or "").strip(), "")
                    )
                    if not resolved_rid or resolved_rid not in corridors_by_id:
                        continue
                    grouped_assignments.setdefault(resolved_rid, []).append(asgn)

                if not grouped_assignments:
                    return {"items": [], "total": 0}

                valid_road_ids = list(grouped_assignments.keys())
                all_segments = (
                    session.execute(
                        select(RoadSegment)
                        .where(
                            RoadSegment.road_id.in_(valid_road_ids),
                            RoadSegment.active.is_(True),
                            RoadSegment.network_layer == "motorable",
                        )
                        .order_by(RoadSegment.segment_key.asc(), RoadSegment.segment_id.asc())
                    )
                    .scalars()
                    .all()
                )

                segments_by_road: Dict[str, List[RoadSegment]] = {}
                authorized_segment_ids: List[str] = []
                way_ids: set[int] = set()
                region_ids: set[str] = set()

                for seg in all_segments:
                    seg_rid = safe_segment_road_id(seg)
                    corridor = corridors_by_id.get(seg_rid or "")
                    if corridor is None:
                        continue
                    if not segment_in_authorized_scope(session, seg, allowed_ids, corridor=corridor):
                        continue
                    segments_by_road.setdefault(corridor.road_id, []).append(seg)
                    authorized_segment_ids.append(seg.segment_id)
                    if seg.primary_osm_way_id:
                        way_ids.add(int(seg.primary_osm_way_id))
                    for rid in (
                        seg.municipality_region_id,
                        seg.subdistrict_region_id,
                        seg.district_region_id,
                        seg.state_region_id,
                    ):
                        if rid:
                            region_ids.add(str(rid))

                if not authorized_segment_ids:
                    return {"items": [], "total": 0}

                for road_asgns in grouped_assignments.values():
                    for a in road_asgns:
                        if a.admin_region_id:
                            region_ids.add(str(a.admin_region_id))

                way_meta_map: Dict[int, RoadWayMetadata] = {}
                if way_ids and "road_way_metadata" in tables:
                    for meta in (
                        session.execute(
                            select(RoadWayMetadata).where(RoadWayMetadata.osm_way_id.in_(list(way_ids)))
                        )
                        .scalars()
                        .all()
                    ):
                        way_meta_map[int(meta.osm_way_id)] = meta

                sources_by_segment: Dict[str, List[RoadSegmentSource]] = {}
                if "road_segment_sources" in tables:
                    for src in (
                        session.execute(
                            select(RoadSegmentSource).where(
                                RoadSegmentSource.segment_id.in_(authorized_segment_ids)
                            )
                        )
                        .scalars()
                        .all()
                    ):
                        sources_by_segment.setdefault(str(src.segment_id), []).append(src)

                region_names: Dict[str, str] = {}
                if region_ids and "admin_regions" in tables:
                    for reg_id, reg_name in session.execute(
                        select(AdminRegion.region_id, AdminRegion.name).where(
                            AdminRegion.region_id.in_(list(region_ids))
                        )
                    ).all():
                        region_names[str(reg_id)] = str(reg_name)

                items: List[Dict[str, object]] = []
                for rid, road_asgns in grouped_assignments.items():
                    corridor = corridors_by_id[rid]
                    segs = segments_by_road.get(rid, [])
                    if not segs:
                        continue

                    asgn_by_segment: Dict[str, InspectionAssignment] = {}
                    for a in road_asgns:
                        sid = str(a.road_segment_id or "").strip()
                        if sid and sid not in asgn_by_segment:
                            asgn_by_segment[sid] = a

                    latest_asgn = road_asgns[0]
                    segment_entries: List[Dict[str, object]] = []

                    for seg in segs:
                        pref_asgn = asgn_by_segment.get(seg.segment_id)
                        coords = self._resolve_segment_coordinates(seg, preferred_assignment=pref_asgn)
                        if coords is None:
                            continue

                        src_rows = sources_by_segment.get(seg.segment_id, [])
                        osm_way_ids: List[int] = []
                        if seg.primary_osm_way_id:
                            osm_way_ids.append(int(seg.primary_osm_way_id))
                        tag_name = None
                        tag_highway = None
                        for src in src_rows:
                            if src.osm_way_id and int(src.osm_way_id) not in osm_way_ids:
                                osm_way_ids.append(int(src.osm_way_id))
                            if src.raw_tags_json and (not tag_name or not tag_highway):
                                try:
                                    parsed_tags = json.loads(src.raw_tags_json)
                                    if isinstance(parsed_tags, dict):
                                        tag_name = tag_name or parsed_tags.get("name")
                                        tag_highway = tag_highway or parsed_tags.get("highway")
                                except Exception:
                                    pass

                        meta = (
                            way_meta_map.get(int(seg.primary_osm_way_id))
                            if seg.primary_osm_way_id
                            else None
                        )
                        seg_road_name = (
                            (meta.name if meta and meta.name else None)
                            or seg.road_name
                            or corridor.road_name
                            or seg.road_ref
                            or (str(tag_name).strip() if tag_name else None)
                            or "Unnamed verified road"
                        )
                        seg_road_type = (
                            corridor.road_type
                            or seg.highway
                            or (str(tag_highway).strip() if tag_highway else None)
                            or ""
                        )

                        seg_region_id = (
                            coords.get("admin_region_id")
                            or seg.municipality_region_id
                            or seg.subdistrict_region_id
                            or seg.district_region_id
                            or seg.state_region_id
                        )
                        seg_region_name = (
                            coords.get("admin_region_name")
                            or (region_names.get(str(seg_region_id)) if seg_region_id else None)
                        )
                        loc_text = str(coords.get("location") or "").strip()
                        if not loc_text:
                            coord_str = f"{float(coords['latitude']):.6f}, {float(coords['longitude']):.6f}"
                            loc_text = " · ".join(
                                p for p in (seg_region_name or seg_road_name, coord_str) if p
                            )

                        segment_entries.append(
                            {
                                "segment_id": seg.segment_id,
                                "road_segment_id": seg.segment_id,
                                "segment_key": seg.segment_key,
                                "road_name": seg_road_name,
                                "road_ref": seg.road_ref,
                                "road_type": seg_road_type,
                                "segment_length_m": round(float(seg.segment_length_m or 0.0), 2),
                                "latitude": coords["latitude"],
                                "longitude": coords["longitude"],
                                "location": loc_text[:255],
                                "admin_region_id": str(seg_region_id) if seg_region_id else None,
                                "admin_region_name": seg_region_name,
                                "match_distance_m": coords["match_distance_m"],
                                "previously_assigned": seg.segment_id in asgn_by_segment,
                                "osm_way_ids": osm_way_ids,
                            }
                        )

                    if not segment_entries:
                        continue

                    seg_by_id = {entry["segment_id"]: entry for entry in segment_entries}
                    default_seg = None
                    for a in road_asgns:
                        a_sid = str(a.road_segment_id or "").strip()
                        if a_sid and a_sid in seg_by_id:
                            default_seg = seg_by_id[a_sid]
                            break
                    if default_seg is None:
                        default_seg = segment_entries[0]

                    corridor_road_name = (
                        corridor.road_name
                        or default_seg["road_name"]
                        or latest_asgn.road_name
                        or "Unnamed verified road"
                    )
                    corridor_road_type = corridor.road_type or default_seg["road_type"] or ""

                    item = {
                        "road_id": corridor.road_id,
                        "road_code": corridor.road_code,
                        "road_name": corridor_road_name,
                        "road_type": corridor_road_type,
                        "source_system": corridor.source_system,
                        "external_road_id": corridor.external_road_id,
                        "assignment_count": len(road_asgns),
                        "has_active_assignment": any(
                            a.status == ASSIGNMENT_STATUS_PENDING for a in road_asgns
                        ),
                        "last_assigned_at": self._format_iso(latest_asgn.created_at),
                        "default_segment_id": default_seg["segment_id"],
                        "road_segment_id": default_seg["segment_id"],
                        "latitude": default_seg["latitude"],
                        "longitude": default_seg["longitude"],
                        "location": default_seg["location"],
                        "admin_region_id": default_seg["admin_region_id"],
                        "admin_region_name": default_seg["admin_region_name"],
                        "match_distance_m": default_seg["match_distance_m"],
                        "location_match_status": "matched",
                        "location_source": "road_segment",
                        "segment_count": len(segment_entries),
                        "segments": segment_entries,
                    }

                    if clean_query:
                        haystack = " ".join(
                            str(v)
                            for v in (
                                item["road_name"],
                                item["road_code"],
                                item["road_id"],
                                item["road_type"],
                                item["location"],
                            )
                            if v
                        ).lower()
                        if clean_query not in haystack:
                            continue

                    items.append(item)
                    if len(items) >= safe_limit:
                        break

                return {
                    "items": items,
                    "total": len(items),
                }
        except AssignmentError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Error listing previously assigned roads (dept=%s)", department_id)
            raise AssignmentUnavailableError() from exc
