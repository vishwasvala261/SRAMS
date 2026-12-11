"""
Civil Engineer Road Inspection service (no Flask objects).

Handles:
- Authoritative IST initiation and submission timestamps.
- Concurrency-safe per-department Inspection ID generation.
- Draft saving & reopening strictly scoped to the owning authenticated engineer.
- Secure multipart photograph upload, validation (Pillow + extension + size), replacement, deletion, and disk storage.
- Strict final submission validation (all mandatory/conditional sections + minimum 5 photographs).
- Department-scoped submitted inspection retrieval for Administration Portal integration (drafts never exposed).
"""

import logging
import os
import uuid
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PIL import Image, UnidentifiedImageError
from sqlalchemy import inspect as sa_inspect, or_, select
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import selectinload

from ..database import Database
from ..gis.geometry_utils import haversine_distance_m
from ..gis.inspection_location import validate_inspection_location
from ..models import (
    ASSIGNMENT_STATUS_COMPLETED,
    ASSIGNMENT_STATUS_PENDING,
    AssignmentActivityHistory,
    Department,
    Engineer,
    Inspection,
    InspectionAssignment,
    InspectionDamageType,
    InspectionPhotograph,
    InspectionSafetyHazard,
)
from ..utils.validators import normalized_road_key, validate_inspection_payload
from .assignment_service import compute_deadline_status
from .id_generation_service import (
    IST,
    IdGenerationError,
    build_inspection_id,
    next_inspection_sequence,
)
from .notification_service import NotificationService

logger = logging.getLogger("srams.inspections")

STATUS_DRAFT = "DRAFT"
STATUS_SUBMITTED = "SUBMITTED"
MIN_INSPECTION_PHOTOS = 5
MAX_TRANSACTION_ATTEMPTS = 5
MAX_ID_COLLISION_SKIPS = 50

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
IMAGE_FORMAT_SPEC = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
}


class InspectionError(Exception):
    """Base user-safe inspection service exception."""

    status = 500
    code = "INSPECTION_OPERATION_FAILED"
    message = "Unable to process inspection right now. Please try again."

    def __init__(self, message: Optional[str] = None, fields: Optional[Dict[str, str]] = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.fields = fields or {}


class InspectionValidationError(InspectionError):
    status = 400
    code = "VALIDATION_ERROR"
    message = "Please review the highlighted fields and try again."


class InspectionUnauthorizedError(InspectionError):
    status = 401
    code = "UNAUTHORIZED"
    message = "Your session has expired. Please sign in again."


class InspectionForbiddenError(InspectionError):
    status = 403
    code = "FORBIDDEN"
    message = "You are not authorized to access this inspection."


class InspectionNotFoundError(InspectionError):
    status = 404
    code = "NOT_FOUND"
    message = "Inspection record was not found."


class InspectionConflictError(InspectionError):
    status = 409
    code = "CONFLICT"
    message = "Submitted inspections cannot be modified."


class InspectionUnavailableError(InspectionError):
    status = 503
    code = "SERVICE_UNAVAILABLE"
    message = "Unable to complete the inspection request right now. Please try again."


def _sanitize_original_filename(filename: Optional[str]) -> str:
    raw = (filename or "photo.jpg").strip().replace("\\", "/")
    base = raw.rsplit("/", 1)[-1]
    cleaned = "".join(ch if ch.isalnum() or ch in {".", "-", "_", " "} else "_" for ch in base).strip()
    if not cleaned:
        cleaned = "photo.jpg"
    return cleaned[:240]


def _extract_extension(filename: Optional[str]) -> str:
    base = (filename or "").strip()
    if "." not in base:
        return ""
    return "." + base.rsplit(".", 1)[-1].lower()


def _safe_unlink(path: Path) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        logger.warning("Failed to remove temporary/orphan photo file", exc_info=True)


class InspectionService:
    def __init__(
        self,
        database: Database,
        upload_dir: Path,
        max_photo_size_bytes: int = 5 * 1024 * 1024,
        max_photos_per_inspection: int = 20,
        notifications: Optional[NotificationService] = None,
        clock: Optional[Callable[[], datetime]] = None,
    ):
        self._db = database
        self._upload_dir = Path(upload_dir).resolve()
        self._upload_dir.mkdir(parents=True, exist_ok=True)
        self._max_photo_size_bytes = max_photo_size_bytes
        self._max_photos = max_photos_per_inspection
        self._notifications = notifications
        self._clock = clock or (lambda: datetime.now(IST))

    def _now_ist(self) -> datetime:
        current = self._clock()
        if current.tzinfo is None:
            return current.replace(tzinfo=IST)
        return current.astimezone(IST)

    def _now_ist_naive(self) -> datetime:
        return self._now_ist().replace(tzinfo=None)

    def _format_ist_iso(self, dt: Optional[datetime]) -> Optional[str]:
        if dt is None:
            return None
        aware = dt.replace(tzinfo=IST) if dt.tzinfo is None else dt.astimezone(IST)
        return aware.isoformat()

    def _safe_photo_disk_path(self, department_id: str, inspection_id: str, stored_filename: str) -> Path:
        target = (self._upload_dir / department_id / inspection_id / stored_filename).resolve()
        try:
            target.relative_to(self._upload_dir)
        except ValueError as exc:
            raise InspectionForbiddenError("Invalid photograph reference.") from exc
        return target

    def _require_engineer_context(self, auth_engineer: Optional[Dict[str, object]]) -> Tuple[str, str]:
        if not isinstance(auth_engineer, dict):
            raise InspectionUnauthorizedError()
        engineer_id = str(auth_engineer.get("engineer_id") or "").strip()
        department_id = str(auth_engineer.get("department_id") or "").strip()
        if not engineer_id or not department_id:
            raise InspectionUnauthorizedError()
        return engineer_id, department_id

    def _require_admin_department(self, auth_user: Optional[Dict[str, object]]) -> str:
        if not isinstance(auth_user, dict):
            raise InspectionUnauthorizedError()
        department_id = str(auth_user.get("department_id") or "").strip()
        if not department_id or not auth_user.get("administration_id"):
            raise InspectionUnauthorizedError()
        return department_id

    def _validate_image_upload(self, filename: Optional[str], stream) -> Tuple[bytes, str, str, int, int, str]:
        safe_name = _sanitize_original_filename(filename)
        ext = _extract_extension(safe_name)
        if ext not in ALLOWED_EXTENSIONS:
            raise InspectionValidationError(
                "Only JPG, JPEG, PNG, and WEBP image files are supported.",
                fields={"photographs": "Unsupported file format. Upload JPG, JPEG, PNG, or WEBP images."},
            )

        raw_bytes = stream.read(self._max_photo_size_bytes + 1)
        if not raw_bytes:
            raise InspectionValidationError(
                "Uploaded photograph file is empty.",
                fields={"photographs": "One or more selected image files are empty."},
            )
        if len(raw_bytes) > self._max_photo_size_bytes:
            max_mb = max(1, self._max_photo_size_bytes // (1024 * 1024))
            raise InspectionValidationError(
                f"Each photograph must be {max_mb} MB or smaller.",
                fields={"photographs": f"Each photograph must not exceed {max_mb} MB."},
            )

        try:
            with Image.open(BytesIO(raw_bytes)) as probe:
                img_format = (probe.format or "").upper()
                probe.verify()
            with Image.open(BytesIO(raw_bytes)) as img:
                width, height = img.size
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise InspectionValidationError(
                "One or more uploaded files are not valid images.",
                fields={"photographs": "Upload valid JPG, JPEG, PNG, or WEBP photographs only."},
            ) from exc

        if img_format not in IMAGE_FORMAT_SPEC or width <= 0 or height <= 0:
            raise InspectionValidationError(
                "Only JPG, JPEG, PNG, and WEBP image files are supported.",
                fields={"photographs": "Unsupported image content."},
            )

        canonical_ext, mime_type = IMAGE_FORMAT_SPEC[img_format]
        return raw_bytes, safe_name, mime_type, width, height, canonical_ext

    def _serialize_inspection(
        self,
        record: Inspection,
        engineer_name: str,
        department_name: str,
        *,
        photo_url_prefix: str = "/api/engineer/inspections",
    ) -> Dict[str, object]:
        initiated = record.initiated_at
        initiated_aware = initiated.replace(tzinfo=IST) if initiated.tzinfo is None else initiated.astimezone(IST)
        photos = [
            {
                "photo_id": photo.photo_id,
                "original_filename": photo.original_filename,
                "mime_type": photo.mime_type,
                "file_size_bytes": photo.file_size_bytes,
                "width": photo.width,
                "height": photo.height,
                "display_order": photo.display_order,
                "uploaded_at": self._format_ist_iso(photo.uploaded_at),
                "url": f"{photo_url_prefix}/{record.inspection_id}/photos/{photo.photo_id}",
            }
            for photo in sorted(record.photographs, key=lambda p: (p.display_order, p.id))
        ]
        return {
            "inspection_id": record.inspection_id,
            "assignment_id": record.assignment_id,
            "status": record.status,
            "initiated_at": initiated_aware.isoformat(),
            "inspection_date": initiated_aware.strftime("%Y-%m-%d"),
            "inspection_time": initiated_aware.strftime("%H:%M"),
            "submitted_at": self._format_ist_iso(record.submitted_at),
            "engineer_id": record.engineer_id,
            "engineer_name": engineer_name,
            "department_id": record.department_id,
            "department_name": department_name,
            "road_id": record.road_id or "",
            "road_name": record.road_name or "",
            "road_location": record.road_location or "",
            "road_segment_id": record.road_segment_id,
            "latitude": record.latitude,
            "longitude": record.longitude,
            "location_match_status": record.location_match_status,
            "location_source": record.location_source,
            "admin_region_id": record.admin_region_id,
            "admin_region_name": record.admin_region_name,
            "match_distance_m": record.match_distance_m,
            "actual_latitude": record.actual_latitude,
            "actual_longitude": record.actual_longitude,
            "actual_gps_accuracy_m": record.actual_gps_accuracy_m,
            "actual_location_captured_at": self._format_ist_iso(record.actual_location_captured_at),
            "actual_location_source": record.actual_location_source,
            "assigned_actual_distance_m": record.assigned_actual_distance_m,
            "actual_location_review_status": record.actual_location_review_status or "UNVERIFIED",
            "additional_location_details": record.additional_location_details or "",
            "is_damage_present": record.is_damage_present,
            "damage_types": [d.damage_type for d in record.damage_types],
            "damage_severity": record.damage_severity or "",
            "other_damage_type": record.other_damage_type or "",
            "damage_remarks": record.damage_remarks or "",
            "safety_condition": record.safety_condition or "",
            "safety_hazards": [h.hazard_type for h in record.safety_hazards],
            "other_safety_hazard": record.other_safety_hazard or "",
            "safety_remarks": record.safety_remarks or "",
            "proposed_maintenance_action": record.proposed_maintenance_action or "",
            "other_maintenance_action": record.other_maintenance_action or "",
            "proposed_maintenance_deadline": (
                record.proposed_maintenance_deadline.isoformat()
                if record.proposed_maintenance_deadline
                else ""
            ),
            "maintenance_remarks": record.maintenance_remarks or "",
            "recommended_priority": record.recommended_priority or "",
            "priority_justification": record.priority_justification or "",
            "calculated_priority": record.calculated_priority,
            "photographs": photos,
            "photo_count": len(photos),
            "updated_at": self._format_ist_iso(record.updated_at),
        }

    def _serialize_summary(self, record: Inspection, engineer_name: str, department_name: str) -> Dict[str, object]:
        initiated_aware = (
            record.initiated_at.replace(tzinfo=IST)
            if record.initiated_at.tzinfo is None
            else record.initiated_at.astimezone(IST)
        )
        return {
            "inspection_id": record.inspection_id,
            "assignment_id": record.assignment_id,
            "status": record.status,
            "initiated_at": initiated_aware.isoformat(),
            "inspection_date": initiated_aware.strftime("%Y-%m-%d"),
            "inspection_time": initiated_aware.strftime("%H:%M"),
            "submitted_at": self._format_ist_iso(record.submitted_at),
            "engineer_id": record.engineer_id,
            "engineer_name": engineer_name,
            "department_id": record.department_id,
            "department_name": department_name,
            "road_id": record.road_id or "",
            "road_name": record.road_name or "",
            "road_location": record.road_location or "",
            "is_damage_present": record.is_damage_present,
            "damage_severity": record.damage_severity or "",
            "safety_condition": record.safety_condition or "",
            "proposed_maintenance_action": record.proposed_maintenance_action or "",
            "proposed_maintenance_deadline": (
                record.proposed_maintenance_deadline.isoformat()
                if record.proposed_maintenance_deadline
                else ""
            ),
            "recommended_priority": record.recommended_priority or "",
            "calculated_priority": record.calculated_priority,
            "photo_count": len(record.photographs),
            "updated_at": self._format_ist_iso(record.updated_at),
        }

    def _apply_validated_fields(self, session, record: Inspection, clean: Dict[str, object]) -> None:
        if clean.get("road_segment_id"):
            department = session.execute(
                select(Department).where(Department.department_id == record.department_id)
            ).scalar_one_or_none()
            if department is None:
                raise InspectionValidationError("Inspection department could not be verified.")
            try:
                clean.update(validate_inspection_location(session, department, clean))
            except ValueError as exc:
                raise InspectionValidationError(
                    str(exc), fields={"road_segment_id": str(exc)}
                ) from exc
        record.road_id = clean["road_id"]
        record.road_name = clean["road_name"]
        record.road_location = clean["road_location"]
        record.additional_location_details = clean["additional_location_details"]
        for field in (
            "road_segment_id", "latitude", "longitude", "location_match_status",
            "location_source", "admin_region_id", "admin_region_name", "match_distance_m",
        ):
            if field in clean:
                setattr(record, field, clean[field])

        actual_fields = (
            "actual_latitude", "actual_longitude", "actual_gps_accuracy_m",
            "actual_location_captured_at", "actual_location_source",
        )
        if any(field in clean for field in actual_fields):
            for field in actual_fields:
                if field in clean:
                    setattr(record, field, clean[field])
            if record.actual_latitude is None or record.actual_longitude is None:
                record.assigned_actual_distance_m = None
                record.actual_location_review_status = "UNVERIFIED"
            else:
                record.assigned_actual_distance_m = (
                    round(haversine_distance_m(record.longitude, record.latitude,
                                               record.actual_longitude, record.actual_latitude), 2)
                    if record.latitude is not None and record.longitude is not None else None
                )
                accuracy_limit = float(os.environ.get("GIS_GPS_MAX_ACCURACY_M", "50"))
                discrepancy_limit = float(os.environ.get("SRAMS_LOCATION_DISCREPANCY_REVIEW_M", "100"))
                if record.actual_gps_accuracy_m is None or record.actual_gps_accuracy_m > accuracy_limit:
                    record.actual_location_review_status = "LOW_ACCURACY"
                elif record.assigned_actual_distance_m is None:
                    record.actual_location_review_status = "UNVERIFIED"
                elif record.assigned_actual_distance_m > discrepancy_limit:
                    record.actual_location_review_status = "REVIEW_REQUIRED"
                else:
                    record.actual_location_review_status = "WITHIN_THRESHOLD"

        record.is_damage_present = clean["is_damage_present"]
        record.damage_severity = clean["damage_severity"]
        record.other_damage_type = clean["other_damage_type"]
        record.damage_remarks = clean["damage_remarks"]

        record.safety_condition = clean["safety_condition"]
        record.other_safety_hazard = clean["other_safety_hazard"]
        record.safety_remarks = clean["safety_remarks"]

        record.proposed_maintenance_action = clean["proposed_maintenance_action"]
        record.other_maintenance_action = clean["other_maintenance_action"]
        record.proposed_maintenance_deadline = clean["proposed_maintenance_deadline"]
        record.maintenance_remarks = clean["maintenance_remarks"]

        record.recommended_priority = clean["recommended_priority"]
        record.priority_justification = clean["priority_justification"]

        # Replace normalized child selections deterministically (delete + flush avoids unique constraint conflicts)
        record.damage_types.clear()
        record.safety_hazards.clear()
        session.flush()

        for dmg in clean["damage_types"]:
            record.damage_types.append(
                InspectionDamageType(inspection_id=record.inspection_id, damage_type=dmg)
            )
        for haz in clean["safety_hazards"]:
            record.safety_hazards.append(
                InspectionSafetyHazard(inspection_id=record.inspection_id, hazard_type=haz)
            )

    def _load_inspection_for_engineer(
        self, session, inspection_id: str, engineer_id: str, department_id: str
    ) -> Tuple[Inspection, str, str]:
        row = session.execute(
            select(Inspection, Engineer.full_name, Department.department_name)
            .join(Engineer, Engineer.engineer_id == Inspection.engineer_id)
            .join(Department, Department.department_id == Inspection.department_id)
            .options(
                selectinload(Inspection.damage_types),
                selectinload(Inspection.safety_hazards),
                selectinload(Inspection.photographs),
            )
            .where(Inspection.inspection_id == inspection_id)
        ).first()
        if row is None:
            raise InspectionNotFoundError()
        record, eng_name, dept_name = row
        if record.department_id != department_id or record.engineer_id != engineer_id:
            raise InspectionForbiddenError()
        return record, eng_name, dept_name

    def _serialize_assignment_ref(self, asgn: InspectionAssignment, now_naive: datetime) -> Dict[str, object]:
        deadline_aware = (
            asgn.deadline.replace(tzinfo=IST) if asgn.deadline.tzinfo is None else asgn.deadline.astimezone(IST)
        )
        return {
            "assignment_id": asgn.assignment_id,
            "road_id": asgn.road_id,
            "road_name": asgn.road_name,
            "location": asgn.location,
            "road_segment_id": asgn.road_segment_id,
            "latitude": asgn.latitude,
            "longitude": asgn.longitude,
            "location_match_status": asgn.location_match_status,
            "location_source": asgn.location_source,
            "admin_region_id": asgn.admin_region_id,
            "admin_region_name": asgn.admin_region_name,
            "match_distance_m": asgn.match_distance_m,
            "deadline": deadline_aware.isoformat(),
            "deadline_display": deadline_aware.strftime("%d %b %Y, %I:%M %p"),
            "status": asgn.status,
            "deadline_status": compute_deadline_status(
                asgn.status, asgn.deadline, asgn.completed_at, now_naive
            ),
        }

    def check_road_assignment_warning(
        self, auth_engineer: Dict[str, object], raw_road_id: str
    ) -> Dict[str, object]:
        _, department_id = self._require_engineer_context(auth_engineer)
        road_key = normalized_road_key(raw_road_id)
        if not road_key:
            return {"active_assignment_exists": False, "warning": ""}
        try:
            with self._db.session() as session:
                row = session.execute(
                    select(InspectionAssignment.assignment_id)
                    .where(
                        InspectionAssignment.normalized_road_id == road_key,
                        InspectionAssignment.status == ASSIGNMENT_STATUS_PENDING,
                        InspectionAssignment.department_id == department_id,
                    )
                ).first()
                if row is not None:
                    return {
                        "active_assignment_exists": True,
                        "warning": (
                            "An active scheduled inspection already exists for this road. "
                            "You can continue with an independent inspection."
                        ),
                    }
                return {"active_assignment_exists": False, "warning": ""}
        except SQLAlchemyError as exc:
            logger.exception("Error checking road active assignment status")
            raise InspectionUnavailableError() from exc

    def get_initiation_context(
        self, auth_engineer: Dict[str, object], assignment_id: Optional[str] = None
    ) -> Dict[str, object]:
        engineer_id, department_id = self._require_engineer_context(auth_engineer)
        now = self._now_ist()
        now_naive = now.astimezone(IST).replace(tzinfo=None)
        clean_asgn_id = (assignment_id or "").strip().upper()
        try:
            with self._db.session() as session:
                row = session.execute(
                    select(
                        Engineer.full_name,
                        Department.department_name,
                        Department.state_name,
                        Department.district_name,
                    )
                    .join(Department, Department.department_id == Engineer.department_id)
                    .where(
                        Engineer.engineer_id == engineer_id,
                        Engineer.department_id == department_id,
                    )
                ).first()
                if row is None:
                    raise InspectionUnauthorizedError()
                full_name, dept_name, state, district = row

                assignment_info = None
                if clean_asgn_id:
                    asgn = session.execute(
                        select(InspectionAssignment).where(
                            InspectionAssignment.assignment_id == clean_asgn_id
                        )
                    ).scalar_one_or_none()
                    if asgn is None:
                        raise InspectionNotFoundError("Inspection assignment was not found.")
                    if asgn.department_id != department_id or asgn.assigned_engineer_id != engineer_id:
                        raise InspectionForbiddenError("You are not assigned to this inspection.")
                    if asgn.status != ASSIGNMENT_STATUS_PENDING:
                        raise InspectionConflictError(
                            "This inspection assignment has already been completed."
                        )
                    assignment_info = self._serialize_assignment_ref(asgn, now_naive)

                return {
                    "inspection_date": now.strftime("%Y-%m-%d"),
                    "inspection_time": now.strftime("%H:%M"),
                    "initiated_at": now.isoformat(),
                    "engineer_id": engineer_id,
                    "engineer_name": full_name,
                    "department_id": department_id,
                    "department_name": dept_name,
                    "state": state,
                    "district": district,
                    "assignment": assignment_info,
                }
        except InspectionError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Failed to fetch inspection initiation context")
            raise InspectionUnavailableError() from exc

    def list_engineer_inspections(
        self, auth_engineer: Dict[str, object], status_filter: Optional[str] = None
    ) -> List[Dict[str, object]]:
        engineer_id, department_id = self._require_engineer_context(auth_engineer)
        if status_filter and status_filter not in {STATUS_DRAFT, STATUS_SUBMITTED}:
            raise InspectionValidationError("Invalid status filter.")
        try:
            with self._db.session() as session:
                stmt = (
                    select(Inspection, Engineer.full_name, Department.department_name)
                    .join(Engineer, Engineer.engineer_id == Inspection.engineer_id)
                    .join(Department, Department.department_id == Inspection.department_id)
                    .options(selectinload(Inspection.photographs))
                    .where(
                        Inspection.engineer_id == engineer_id,
                        Inspection.department_id == department_id,
                    )
                )
                if status_filter:
                    stmt = stmt.where(Inspection.status == status_filter)
                stmt = stmt.order_by(Inspection.updated_at.desc(), Inspection.id.desc())
                rows = session.execute(stmt).all()
                return [
                    self._serialize_summary(record, eng_name, dept_name)
                    for record, eng_name, dept_name in rows
                ]
        except InspectionError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Failed to list engineer inspections (engineer=%s)", engineer_id)
            raise InspectionUnavailableError() from exc

    def get_engineer_inspection(
        self, auth_engineer: Dict[str, object], inspection_id: str
    ) -> Dict[str, object]:
        engineer_id, department_id = self._require_engineer_context(auth_engineer)
        clean_id = (inspection_id or "").strip().upper()
        if not clean_id:
            raise InspectionNotFoundError()
        now_naive = self._now_ist_naive()
        try:
            with self._db.session() as session:
                record, eng_name, dept_name = self._load_inspection_for_engineer(
                    session, clean_id, engineer_id, department_id
                )
                result = self._serialize_inspection(record, eng_name, dept_name)
                if record.assignment_id:
                    asgn = session.execute(
                        select(InspectionAssignment).where(
                            InspectionAssignment.assignment_id == record.assignment_id
                        )
                    ).scalar_one_or_none()
                    if asgn is not None:
                        result["assignment"] = self._serialize_assignment_ref(asgn, now_naive)
                return result
        except InspectionError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Failed to load engineer inspection (%s)", clean_id)
            raise InspectionUnavailableError() from exc

    def _validate_and_lock_assignment_for_engineer(
        self,
        session,
        assignment_id: str,
        engineer_id: str,
        department_id: str,
    ) -> InspectionAssignment:
        asgn = session.execute(
            select(InspectionAssignment)
            .where(InspectionAssignment.assignment_id == assignment_id)
            .with_for_update()
        ).scalar_one_or_none()
        if asgn is None:
            raise InspectionNotFoundError("Linked inspection assignment was not found.")
        if asgn.department_id != department_id or asgn.assigned_engineer_id != engineer_id:
            raise InspectionForbiddenError("You are not authorized to inspect this assignment.")
        if asgn.status != ASSIGNMENT_STATUS_PENDING:
            raise InspectionConflictError("This inspection assignment has already been completed.")
        return asgn

    def save_draft(self, auth_engineer: Dict[str, object], payload: dict) -> Dict[str, object]:
        engineer_id, department_id = self._require_engineer_context(auth_engineer)
        existing_id = str(payload.get("inspection_id") or "").strip().upper()
        requested_asgn_id = str(payload.get("assignment_id") or "").strip().upper() or None
        now_ist = self._now_ist()
        now_naive = now_ist.replace(tzinfo=None)

        for attempt in range(MAX_TRANSACTION_ATTEMPTS):
            try:
                with self._db.session() as session, session.begin():
                    if existing_id:
                        record, eng_name, dept_name = self._load_inspection_for_engineer(
                            session, existing_id, engineer_id, department_id
                        )
                        if record.status != STATUS_DRAFT:
                            raise InspectionConflictError("Submitted inspections cannot be saved as draft.")

                        asgn = None
                        effective_payload = dict(payload)
                        if record.assignment_id:
                            asgn = self._validate_and_lock_assignment_for_engineer(
                                session, record.assignment_id, engineer_id, department_id
                            )
                            effective_payload["road_id"] = asgn.road_id
                            effective_payload["road_name"] = asgn.road_name
                            effective_payload["road_location"] = asgn.location
                            effective_payload.update({
                                "road_segment_id": asgn.road_segment_id,
                                "latitude": asgn.latitude,
                                "longitude": asgn.longitude,
                                "location_match_status": asgn.location_match_status,
                                "location_source": asgn.location_source,
                                "admin_region_id": asgn.admin_region_id,
                                "admin_region_name": asgn.admin_region_name,
                                "match_distance_m": asgn.match_distance_m,
                                "manual_pin_confirmed": asgn.location_match_status == "unmatched",
                            })

                        clean, errors = validate_inspection_payload(
                            effective_payload, record.initiated_at.date(), strict=False
                        )
                        if errors:
                            raise InspectionValidationError(fields=errors)

                        self._apply_validated_fields(session, record, clean)
                        record.updated_at = now_naive
                        session.flush()
                        result = self._serialize_inspection(record, eng_name, dept_name)
                        if asgn is not None:
                            result["assignment"] = self._serialize_assignment_ref(asgn, now_naive)
                        elif clean.get("road_id"):
                            warn_row = session.execute(
                                select(InspectionAssignment.assignment_id).where(
                                    InspectionAssignment.normalized_road_id == normalized_road_key(clean["road_id"]),
                                    InspectionAssignment.status == ASSIGNMENT_STATUS_PENDING,
                                    InspectionAssignment.department_id == department_id,
                                )
                            ).first()
                            result["active_assignment_warning"] = (
                                "An active scheduled inspection already exists for this road. You can continue with an independent inspection."
                                if warn_row is not None
                                else ""
                            )
                        return result

                    # New draft creation: load verified engineer + department and generate Inspection ID
                    info_row = session.execute(
                        select(Engineer.full_name, Department.department_name, Department.state_code)
                        .join(Department, Department.department_id == Engineer.department_id)
                        .where(
                            Engineer.engineer_id == engineer_id,
                            Engineer.department_id == department_id,
                        )
                    ).first()
                    if info_row is None:
                        raise InspectionUnauthorizedError()
                    eng_name, dept_name, state_code = info_row

                    asgn = None
                    effective_payload = dict(payload)
                    if requested_asgn_id:
                        asgn = self._validate_and_lock_assignment_for_engineer(
                            session, requested_asgn_id, engineer_id, department_id
                        )
                        effective_payload["road_id"] = asgn.road_id
                        effective_payload["road_name"] = asgn.road_name
                        effective_payload["road_location"] = asgn.location
                        effective_payload.update({
                            "road_segment_id": asgn.road_segment_id,
                            "latitude": asgn.latitude,
                            "longitude": asgn.longitude,
                            "location_match_status": asgn.location_match_status,
                            "location_source": asgn.location_source,
                            "admin_region_id": asgn.admin_region_id,
                            "admin_region_name": asgn.admin_region_name,
                            "match_distance_m": asgn.match_distance_m,
                            "manual_pin_confirmed": asgn.location_match_status == "unmatched",
                        })

                    clean, errors = validate_inspection_payload(
                        effective_payload, now_ist.date(), strict=False
                    )
                    if errors:
                        raise InspectionValidationError(fields=errors)

                    candidate_id = ""
                    for _ in range(MAX_ID_COLLISION_SKIPS):
                        seq = next_inspection_sequence(session, department_id)
                        candidate = build_inspection_id(state_code, seq, now=now_ist)
                        exists = session.execute(
                            select(Inspection.id).where(Inspection.inspection_id == candidate)
                        ).first()
                        if exists is None:
                            candidate_id = candidate
                            break
                    if not candidate_id:
                        raise InspectionUnavailableError("Unable to generate a unique Inspection ID.")

                    record = Inspection(
                        inspection_id=candidate_id,
                        assignment_id=asgn.assignment_id if asgn else None,
                        submitted_assignment_key=None,
                        department_id=department_id,
                        engineer_id=engineer_id,
                        status=STATUS_DRAFT,
                        initiated_at=now_naive,
                        created_at=now_naive,
                        updated_at=now_naive,
                        road_segment_id=clean.get("road_segment_id"),
                        latitude=clean.get("latitude"),
                        longitude=clean.get("longitude"),
                        location_match_status=clean.get("location_match_status"),
                        location_source=clean.get("location_source"),
                        admin_region_id=clean.get("admin_region_id"),
                        admin_region_name=clean.get("admin_region_name"),
                        match_distance_m=clean.get("match_distance_m"),
                    )
                    session.add(record)
                    session.flush()
                    self._apply_validated_fields(session, record, clean)
                    session.flush()
                    result = self._serialize_inspection(record, eng_name, dept_name)
                    if asgn is not None:
                        result["assignment"] = self._serialize_assignment_ref(asgn, now_naive)
                    elif clean.get("road_id"):
                        warn_row = session.execute(
                            select(InspectionAssignment.assignment_id).where(
                                InspectionAssignment.normalized_road_id == normalized_road_key(clean["road_id"]),
                                InspectionAssignment.status == ASSIGNMENT_STATUS_PENDING,
                                InspectionAssignment.department_id == department_id,
                            )
                        ).first()
                        result["active_assignment_warning"] = (
                            "An active scheduled inspection already exists for this road. You can continue with an independent inspection."
                            if warn_row is not None
                            else ""
                        )
                    return result

            except InspectionError:
                raise
            except IdGenerationError as exc:
                logger.exception("Inspection ID generation failed (department=%s)", department_id)
                raise InspectionUnavailableError() from exc
            except (IntegrityError, OperationalError) as exc:
                if attempt < MAX_TRANSACTION_ATTEMPTS - 1:
                    logger.warning("Retrying inspection draft transaction after concurrency conflict (attempt=%d)", attempt + 1)
                    continue
                logger.exception("Inspection draft failed after transaction retries")
                raise InspectionUnavailableError() from exc
            except SQLAlchemyError as exc:
                logger.exception("Database error while saving inspection draft")
                raise InspectionUnavailableError() from exc

        raise InspectionUnavailableError()

    def upload_photos(
        self, auth_engineer: Dict[str, object], inspection_id: str, files: list
    ) -> Dict[str, object]:
        engineer_id, department_id = self._require_engineer_context(auth_engineer)
        clean_id = (inspection_id or "").strip().upper()
        if not files:
            raise InspectionValidationError(
                "Please select at least one photograph to upload.",
                fields={"photographs": "Select at least one image file."},
            )

        parsed_files: List[Tuple[bytes, str, str, int, int, str]] = [
            self._validate_image_upload(getattr(f, "filename", None), f.stream) for f in files
        ]

        written_paths: List[Path] = []
        now_naive = self._now_ist_naive()
        try:
            with self._db.session() as session, session.begin():
                record, eng_name, dept_name = self._load_inspection_for_engineer(
                    session, clean_id, engineer_id, department_id
                )
                if record.status != STATUS_DRAFT:
                    raise InspectionConflictError("Photographs cannot be added to a submitted inspection.")

                existing_count = len(record.photographs)
                if existing_count + len(parsed_files) > self._max_photos:
                    raise InspectionValidationError(
                        f"A maximum of {self._max_photos} photographs can be attached to an inspection.",
                        fields={
                            "photographs": f"Maximum {self._max_photos} photographs allowed per inspection."
                        },
                    )

                next_order = (
                    max((p.display_order for p in record.photographs), default=-1) + 1
                )

                for raw_bytes, safe_name, mime_type, width, height, canonical_ext in parsed_files:
                    photo_id = str(uuid.uuid4())
                    stored_filename = f"{photo_id}{canonical_ext}"
                    disk_path = self._safe_photo_disk_path(department_id, clean_id, stored_filename)
                    disk_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(disk_path, "wb") as out_fp:
                        out_fp.write(raw_bytes)
                    written_paths.append(disk_path)

                    photo_row = InspectionPhotograph(
                        photo_id=photo_id,
                        inspection_id=clean_id,
                        department_id=department_id,
                        engineer_id=engineer_id,
                        original_filename=safe_name,
                        stored_filename=stored_filename,
                        mime_type=mime_type,
                        file_size_bytes=len(raw_bytes),
                        width=width,
                        height=height,
                        display_order=next_order,
                        uploaded_at=now_naive,
                    )
                    record.photographs.append(photo_row)
                    next_order += 1

                record.updated_at = now_naive
                session.flush()
                return self._serialize_inspection(record, eng_name, dept_name)

        except Exception:
            for path in written_paths:
                _safe_unlink(path)
            raise

    def replace_photo(
        self, auth_engineer: Dict[str, object], inspection_id: str, photo_id: str, file_storage
    ) -> Dict[str, object]:
        engineer_id, department_id = self._require_engineer_context(auth_engineer)
        clean_id = (inspection_id or "").strip().upper()
        clean_photo_id = (photo_id or "").strip()
        if file_storage is None:
            raise InspectionValidationError(
                "Select a replacement photograph file.",
                fields={"photographs": "Select a valid image file to replace."},
            )

        raw_bytes, safe_name, mime_type, width, height, canonical_ext = self._validate_image_upload(
            getattr(file_storage, "filename", None), file_storage.stream
        )

        new_path: Optional[Path] = None
        old_path: Optional[Path] = None
        now_naive = self._now_ist_naive()

        try:
            with self._db.session() as session, session.begin():
                record, eng_name, dept_name = self._load_inspection_for_engineer(
                    session, clean_id, engineer_id, department_id
                )
                if record.status != STATUS_DRAFT:
                    raise InspectionConflictError("Photographs cannot be modified on a submitted inspection.")

                target_photo = next(
                    (p for p in record.photographs if p.photo_id == clean_photo_id), None
                )
                if target_photo is None:
                    raise InspectionNotFoundError("Photograph was not found.")

                old_path = self._safe_photo_disk_path(
                    department_id, clean_id, target_photo.stored_filename
                )
                new_stored_filename = f"{clean_photo_id}_{uuid.uuid4().hex[:8]}{canonical_ext}"
                new_path = self._safe_photo_disk_path(
                    department_id, clean_id, new_stored_filename
                )
                new_path.parent.mkdir(parents=True, exist_ok=True)
                with open(new_path, "wb") as out_fp:
                    out_fp.write(raw_bytes)

                target_photo.original_filename = safe_name
                target_photo.stored_filename = new_stored_filename
                target_photo.mime_type = mime_type
                target_photo.file_size_bytes = len(raw_bytes)
                target_photo.width = width
                target_photo.height = height
                target_photo.uploaded_at = now_naive
                record.updated_at = now_naive
                session.flush()
                serialized = self._serialize_inspection(record, eng_name, dept_name)
        except Exception:
            if new_path is not None:
                _safe_unlink(new_path)
            raise

        if old_path is not None and old_path != new_path:
            _safe_unlink(old_path)
        return serialized

    def delete_photo(
        self, auth_engineer: Dict[str, object], inspection_id: str, photo_id: str
    ) -> Dict[str, object]:
        engineer_id, department_id = self._require_engineer_context(auth_engineer)
        clean_id = (inspection_id or "").strip().upper()
        clean_photo_id = (photo_id or "").strip()
        old_path: Optional[Path] = None
        now_naive = self._now_ist_naive()

        with self._db.session() as session, session.begin():
            record, eng_name, dept_name = self._load_inspection_for_engineer(
                session, clean_id, engineer_id, department_id
            )
            if record.status != STATUS_DRAFT:
                raise InspectionConflictError("Photographs cannot be removed from a submitted inspection.")

            target_photo = next(
                (p for p in record.photographs if p.photo_id == clean_photo_id), None
            )
            if target_photo is None:
                raise InspectionNotFoundError("Photograph was not found.")

            old_path = self._safe_photo_disk_path(
                department_id, clean_id, target_photo.stored_filename
            )
            record.photographs.remove(target_photo)
            record.updated_at = now_naive
            session.flush()
            serialized = self._serialize_inspection(record, eng_name, dept_name)

        if old_path is not None:
            _safe_unlink(old_path)
        return serialized

    def get_engineer_photo_file(
        self, auth_engineer: Dict[str, object], inspection_id: str, photo_id: str
    ) -> Tuple[Path, str, str]:
        engineer_id, department_id = self._require_engineer_context(auth_engineer)
        clean_id = (inspection_id or "").strip().upper()
        clean_photo_id = (photo_id or "").strip()

        with self._db.session() as session:
            record, _, _ = self._load_inspection_for_engineer(
                session, clean_id, engineer_id, department_id
            )
            photo = next((p for p in record.photographs if p.photo_id == clean_photo_id), None)
            if photo is None:
                raise InspectionNotFoundError("Photograph was not found.")
            disk_path = self._safe_photo_disk_path(
                record.department_id, record.inspection_id, photo.stored_filename
            )
            if not disk_path.exists():
                raise InspectionNotFoundError("Photograph file is unavailable.")
            return disk_path, photo.mime_type, photo.original_filename

    @staticmethod
    def _compute_inspection_priority(record: Inspection) -> str:
        """Deterministic inspection priority classification from verified damage & safety factors."""
        if not record.is_damage_present and (record.safety_condition or "") != "Unsafe":
            return "Low"
        sev = (record.damage_severity or "").strip()
        is_unsafe = (record.safety_condition or "").strip() == "Unsafe"
        hazard_count = len(record.safety_hazards or [])
        if sev == "Critical" or (sev == "Severe" and is_unsafe) or hazard_count >= 3:
            return "Immediate"
        if sev == "Severe" or is_unsafe or (sev == "Moderate" and hazard_count >= 1):
            return "High"
        if sev == "Moderate" or record.is_damage_present:
            return "Moderate"
        return "Low"

    @staticmethod
    def _sync_inspection_to_gis(
        session,
        record: Inspection,
        department_id: str,
        engineer_id: str,
        now_naive: datetime,
    ) -> None:
        """Synchronize submitted portal inspections with GIS RoadSegment, MaintenanceAction & RoadAssessment."""
        raw_road = (record.road_id or "").strip()
        if not raw_road:
            return
        bind_insp = sa_inspect(session.get_bind())
        if not (
            bind_insp.has_table("road_segments")
            and bind_insp.has_table("road_assessments")
            and bind_insp.has_table("road_maintenance_actions")
        ):
            return

        from ..models.auth_roles import RoadMaintenanceAction
        from ..models.gis import RoadAssessment, RoadSegment, RoadWayMetadata
        from ..gis.constants import ROAD_IMPORTANCE_WEIGHTS
        from ..gis.mvt_service import invalidate_mvt_tile_cache
        from ..gis.national_overview import invalidate_activation_cache
        from ..gis.search_service import invalidate_search_cache
        from .auth_service import resolve_department_gis_scope

        dept = session.execute(
            select(Department).where(Department.department_id == department_id)
        ).scalar_one_or_none()
        allowed_ids: List[str] = []
        if dept is not None:
            scope = resolve_department_gis_scope(session, dept)
            allowed_ids = [str(r) for r in (scope.get("authorized_region_ids") or []) if r]

        stmt = (
            select(RoadSegment)
            .outerjoin(RoadWayMetadata, RoadSegment.primary_osm_way_id == RoadWayMetadata.osm_way_id)
            .where(
                RoadSegment.active.is_(True),
                or_(
                    RoadSegment.segment_id == raw_road,
                    RoadSegment.segment_key == raw_road.lower(),
                    RoadSegment.road_ref == raw_road,
                    RoadSegment.road_name == raw_road,
                    RoadWayMetadata.raw_ref == raw_road,
                ),
            )
        )
        if allowed_ids:
            stmt = stmt.where(
                or_(
                    RoadSegment.country_region_id.in_(allowed_ids),
                    RoadSegment.state_region_id.in_(allowed_ids),
                    RoadSegment.district_region_id.in_(allowed_ids),
                    RoadSegment.subdistrict_region_id.in_(allowed_ids),
                    RoadSegment.municipality_region_id.in_(allowed_ids),
                )
            )
        seg = session.execute(stmt.limit(1)).scalar_one_or_none()
        if seg is None:
            return

        record.calculated_priority = InspectionService._compute_inspection_priority(record)

        sev = (record.damage_severity or "").strip()
        is_unsafe = (record.safety_condition or "").strip() == "Unsafe"
        if not record.is_damage_present and not is_unsafe:
            new_cond = "green"
        elif sev in {"Critical", "Severe"} or is_unsafe:
            new_cond = "red"
        else:
            new_cond = "yellow"

        prio_map = {"Immediate": "critical", "High": "high", "Moderate": "medium", "Low": "low"}
        raw_prio = (record.recommended_priority or record.calculated_priority or "Moderate").strip()
        new_prio = prio_map.get(raw_prio, "medium")

        cond_weight = {"red": 1.0, "yellow": 0.6, "green": 0.15}[new_cond]
        importance = ROAD_IMPORTANCE_WEIGHTS.get(seg.highway, 0.35)
        prio_score = round((cond_weight * 60.0) + (importance * 25.0) + min(int(seg.report_count or 0) * 2.0, 15.0), 2)

        prev_cond, prev_prio = seg.condition, seg.maintenance_priority
        seg.condition = new_cond
        seg.assessment_status = "verified"
        seg.maintenance_priority = new_prio
        seg.maintenance_priority_score = prio_score
        seg.last_assessed_at = now_naive

        action_note = " | ".join(
            part
            for part in (
                f"Inspection {record.inspection_id}",
                record.proposed_maintenance_action,
                record.damage_remarks,
            )
            if part
        )[:2000]
        session.add(
            RoadMaintenanceAction(
                segment_id=seg.segment_id,
                actor_role="civil_engineer",
                actor_id=engineer_id,
                department_id=department_id,
                assigned_engineer_code=engineer_id,
                scheduled_date=(
                    record.proposed_maintenance_deadline.isoformat()
                    if record.proposed_maintenance_deadline
                    else None
                ),
                previous_condition=prev_cond,
                new_condition=new_cond,
                previous_priority=prev_prio,
                new_priority=new_prio,
                work_status="scheduled" if record.proposed_maintenance_deadline else "reported",
                inspection_notes=action_note or None,
                evidence_privacy_status="no_image",
                created_at=now_naive,
            )
        )
        session.add(
            RoadAssessment(
                segment_id=seg.segment_id,
                condition=new_cond,
                assessment_status="verified",
                evidence_count=max(1, int(seg.report_count or 0)),
                unique_damage_count=len(record.damage_types or []) or (1 if record.is_damage_present else 0),
                priority_score=prio_score,
                maintenance_priority=new_prio,
                algorithm_version="engineer_inspection_v1",
                assessed_at=now_naive,
            )
        )
        invalidate_mvt_tile_cache()
        invalidate_activation_cache()
        invalidate_search_cache()

    def submit_inspection(
        self,
        auth_engineer: Dict[str, object],
        inspection_id: str,
        payload: Optional[dict] = None,
    ) -> Dict[str, object]:
        engineer_id, department_id = self._require_engineer_context(auth_engineer)
        clean_id = (inspection_id or "").strip().upper()
        now_naive = self._now_ist_naive()

        try:
            with self._db.session() as session, session.begin():
                record, eng_name, dept_name = self._load_inspection_for_engineer(
                    session, clean_id, engineer_id, department_id
                )
                if record.status != STATUS_DRAFT:
                    raise InspectionConflictError("This inspection has already been submitted.")

                payload_dict = payload if isinstance(payload, dict) and payload else None
                requested_asgn_id = (
                    str(payload_dict.get("assignment_id") or "").strip().upper()
                    if payload_dict
                    else ""
                )
                effective_asgn_id = record.assignment_id or (requested_asgn_id or None)

                asgn = None
                if effective_asgn_id:
                    asgn = self._validate_and_lock_assignment_for_engineer(
                        session, effective_asgn_id, engineer_id, department_id
                    )
                    record.assignment_id = asgn.assignment_id

                data_to_validate = (
                    dict(payload_dict)
                    if payload_dict is not None
                    else {
                        "road_id": record.road_id,
                        "road_name": record.road_name,
                        "road_location": record.road_location,
                        "additional_location_details": record.additional_location_details,
                        "is_damage_present": record.is_damage_present,
                        "damage_types": [d.damage_type for d in record.damage_types],
                        "damage_severity": record.damage_severity,
                        "other_damage_type": record.other_damage_type,
                        "damage_remarks": record.damage_remarks,
                        "safety_condition": record.safety_condition,
                        "safety_hazards": [h.hazard_type for h in record.safety_hazards],
                        "other_safety_hazard": record.other_safety_hazard,
                        "safety_remarks": record.safety_remarks,
                        "proposed_maintenance_action": record.proposed_maintenance_action,
                        "other_maintenance_action": record.other_maintenance_action,
                        "proposed_maintenance_deadline": (
                            record.proposed_maintenance_deadline.isoformat()
                            if record.proposed_maintenance_deadline
                            else ""
                        ),
                        "maintenance_remarks": record.maintenance_remarks,
                        "recommended_priority": record.recommended_priority,
                        "priority_justification": record.priority_justification,
                    }
                )

                if asgn is not None:
                    data_to_validate["road_id"] = asgn.road_id
                    data_to_validate["road_name"] = asgn.road_name
                    data_to_validate["road_location"] = asgn.location
                    data_to_validate.update({
                        "road_segment_id": asgn.road_segment_id,
                        "latitude": asgn.latitude,
                        "longitude": asgn.longitude,
                        "location_match_status": asgn.location_match_status,
                        "location_source": asgn.location_source,
                        "admin_region_id": asgn.admin_region_id,
                        "admin_region_name": asgn.admin_region_name,
                        "match_distance_m": asgn.match_distance_m,
                        "manual_pin_confirmed": asgn.location_match_status == "unmatched",
                    })

                clean, errors = validate_inspection_payload(
                    data_to_validate,
                    record.initiated_at.date(),
                    strict=True,
                    allow_manual_pin=asgn is not None and asgn.location_match_status == "unmatched",
                )

                photo_count = len(record.photographs)
                if photo_count < MIN_INSPECTION_PHOTOS:
                    errors["photographs"] = (
                        f"At least {MIN_INSPECTION_PHOTOS} road photographs are required before submission "
                        f"({photo_count}/{MIN_INSPECTION_PHOTOS} uploaded)."
                    )

                if errors:
                    raise InspectionValidationError(
                        "Please complete all required inspection fields and upload at least 5 photographs.",
                        fields=errors,
                    )

                self._apply_validated_fields(session, record, clean)
                record.status = STATUS_SUBMITTED
                record.submitted_at = now_naive
                record.updated_at = now_naive
                self._sync_inspection_to_gis(session, record, department_id, engineer_id, now_naive)

                completed_assignment_payload = None
                if asgn is not None:
                    record.submitted_assignment_key = asgn.assignment_id
                    asgn.status = ASSIGNMENT_STATUS_COMPLETED
                    asgn.completed_at = now_naive
                    asgn.completed_report_id = record.inspection_id
                    asgn.active_road_key = None
                    asgn.updated_at = now_naive

                    dl_status = compute_deadline_status(
                        ASSIGNMENT_STATUS_COMPLETED, asgn.deadline, now_naive, now_naive
                    )
                    session.add(
                        AssignmentActivityHistory(
                            activity_id=str(uuid.uuid4()),
                            assignment_id=asgn.assignment_id,
                            actor_type="ENGINEER",
                            actor_id=engineer_id,
                            actor_name=eng_name,
                            action_type="COMPLETED",
                            summary=(
                                f"Submitted inspection report {record.inspection_id}; "
                                f"assignment completed ({dl_status})."
                            ),
                            old_values={"status": ASSIGNMENT_STATUS_PENDING},
                            new_values={
                                "status": ASSIGNMENT_STATUS_COMPLETED,
                                "completed_report_id": record.inspection_id,
                                "deadline_status": dl_status,
                                "completed_at": self._format_ist_iso(now_naive),
                            },
                            created_at=now_naive,
                        )
                    )
                    if self._notifications is not None:
                        self._notifications.notify_department_admins_completed(
                            session,
                            department_id=department_id,
                            assignment_id=asgn.assignment_id,
                            inspection_id=record.inspection_id,
                            road_id=asgn.road_id,
                            road_name=asgn.road_name,
                            engineer_name=eng_name,
                            deadline_status=dl_status,
                        )
                    completed_assignment_payload = self._serialize_assignment_ref(asgn, now_naive)

                session.flush()

                logger.info(
                    "Inspection submitted successfully (inspection_id=%s, assignment_id=%s, engineer=%s, department=%s, photos=%d)",
                    record.inspection_id,
                    record.assignment_id,
                    engineer_id,
                    department_id,
                    photo_count,
                )
                result = self._serialize_inspection(record, eng_name, dept_name)
                if completed_assignment_payload is not None:
                    result["completed_assignment"] = completed_assignment_payload
                return result

        except InspectionError:
            raise
        except IntegrityError as exc:
            logger.warning("Duplicate submission blocked by uniqueness constraint (%s)", clean_id)
            raise InspectionConflictError(
                "An inspection report has already been submitted for this assignment."
            ) from exc
        except SQLAlchemyError as exc:
            logger.exception("Database error during inspection submission (%s)", clean_id)
            raise InspectionUnavailableError() from exc

    def list_department_submitted_inspections(
        self, auth_user: Dict[str, object]
    ) -> List[Dict[str, object]]:
        """Read-only endpoint for department administrators; drafts are never returned."""
        department_id = self._require_admin_department(auth_user)
        now_naive = self._now_ist_naive()
        try:
            with self._db.session() as session:
                rows = session.execute(
                    select(Inspection, Engineer.full_name, Department.department_name)
                    .join(Engineer, Engineer.engineer_id == Inspection.engineer_id)
                    .join(Department, Department.department_id == Inspection.department_id)
                    .options(
                        selectinload(Inspection.damage_types),
                        selectinload(Inspection.safety_hazards),
                        selectinload(Inspection.photographs),
                    )
                    .where(
                        Inspection.department_id == department_id,
                        Inspection.status == STATUS_SUBMITTED,
                    )
                    .order_by(Inspection.submitted_at.desc(), Inspection.id.desc())
                ).all()

                asgn_ids = [rec.assignment_id for rec, _, _ in rows if rec.assignment_id]
                asgn_map: Dict[str, InspectionAssignment] = {}
                if asgn_ids:
                    asgn_rows = session.execute(
                        select(InspectionAssignment).where(
                            InspectionAssignment.assignment_id.in_(asgn_ids),
                            InspectionAssignment.department_id == department_id,
                        )
                    ).scalars().all()
                    asgn_map = {a.assignment_id: a for a in asgn_rows}

                items = []
                for record, eng_name, dept_name in rows:
                    serialized = self._serialize_inspection(
                        record,
                        eng_name,
                        dept_name,
                        photo_url_prefix="/api/admin/inspections",
                    )
                    if record.assignment_id and record.assignment_id in asgn_map:
                        serialized["assignment"] = self._serialize_assignment_ref(
                            asgn_map[record.assignment_id], now_naive
                        )
                    items.append(serialized)
                return items
        except InspectionError:
            raise
        except SQLAlchemyError as exc:
            logger.exception(
                "Database error listing submitted department inspections (department=%s)",
                department_id,
            )
            raise InspectionUnavailableError() from exc

    def get_admin_inspection(
        self, auth_user: Dict[str, object], inspection_id: str
    ) -> Dict[str, object]:
        """Department-scoped read-only detail for a submitted inspection (drafts excluded)."""
        department_id = self._require_admin_department(auth_user)
        clean_id = (inspection_id or "").strip().upper()
        if not clean_id:
            raise InspectionNotFoundError()
        now_naive = self._now_ist_naive()
        try:
            with self._db.session() as session:
                row = session.execute(
                    select(Inspection, Engineer.full_name, Department.department_name)
                    .join(Engineer, Engineer.engineer_id == Inspection.engineer_id)
                    .join(Department, Department.department_id == Inspection.department_id)
                    .options(
                        selectinload(Inspection.damage_types),
                        selectinload(Inspection.safety_hazards),
                        selectinload(Inspection.photographs),
                    )
                    .where(
                        Inspection.inspection_id == clean_id,
                        Inspection.department_id == department_id,
                        Inspection.status == STATUS_SUBMITTED,
                    )
                ).first()
                if row is None:
                    raise InspectionNotFoundError()
                record, eng_name, dept_name = row
                result = self._serialize_inspection(
                    record,
                    eng_name,
                    dept_name,
                    photo_url_prefix="/api/admin/inspections",
                )
                if record.assignment_id:
                    asgn = session.execute(
                        select(InspectionAssignment).where(
                            InspectionAssignment.assignment_id == record.assignment_id,
                            InspectionAssignment.department_id == department_id,
                        )
                    ).scalar_one_or_none()
                    if asgn is not None:
                        result["assignment"] = self._serialize_assignment_ref(asgn, now_naive)
                return result
        except InspectionError:
            raise
        except SQLAlchemyError as exc:
            logger.exception(
                "Database error loading submitted inspection detail (%s, department=%s)",
                clean_id,
                department_id,
            )
            raise InspectionUnavailableError() from exc

    def get_admin_photo_file(
        self, auth_user: Dict[str, object], inspection_id: str, photo_id: str
    ) -> Tuple[Path, str, str]:
        department_id = self._require_admin_department(auth_user)
        clean_id = (inspection_id or "").strip().upper()
        clean_photo_id = (photo_id or "").strip()

        with self._db.session() as session:
            record = session.execute(
                select(Inspection)
                .options(selectinload(Inspection.photographs))
                .where(
                    Inspection.inspection_id == clean_id,
                    Inspection.department_id == department_id,
                    Inspection.status == STATUS_SUBMITTED,
                )
            ).scalar_one_or_none()
            if record is None:
                raise InspectionNotFoundError()

            photo = next((p for p in record.photographs if p.photo_id == clean_photo_id), None)
            if photo is None:
                raise InspectionNotFoundError("Photograph was not found.")
            disk_path = self._safe_photo_disk_path(
                record.department_id, record.inspection_id, photo.stored_filename
            )
            if not disk_path.exists():
                raise InspectionNotFoundError("Photograph file is unavailable.")
            return disk_path, photo.mime_type, photo.original_filename

    @staticmethod
    def _compute_inspection_priority(record: Inspection) -> str:
        """Deterministic inspection priority classification from verified damage & safety factors."""
        if not record.is_damage_present and (record.safety_condition or "") != "Unsafe":
            return "Low"
        sev = (record.damage_severity or "").strip()
        is_unsafe = (record.safety_condition or "").strip() == "Unsafe"
        hazard_count = len(record.safety_hazards or [])
        if sev == "Critical" or (sev == "Severe" and is_unsafe) or hazard_count >= 3:
            return "Immediate"
        if sev == "Severe" or is_unsafe or (sev == "Moderate" and hazard_count >= 1):
            return "High"
        if sev == "Moderate" or record.is_damage_present:
            return "Moderate"
        return "Low"

    @staticmethod
    def _sync_inspection_to_gis(
        session,
        record: Inspection,
        department_id: str,
        engineer_id: str,
        now_naive: datetime,
    ) -> None:
        """Synchronize submitted portal inspections with GIS RoadSegment, MaintenanceAction & RoadAssessment."""
        raw_road = (record.road_id or "").strip()
        if not raw_road:
            return
        bind_insp = sa_inspect(session.get_bind())
        if not (
            bind_insp.has_table("road_segments")
            and bind_insp.has_table("road_assessments")
            and bind_insp.has_table("road_maintenance_actions")
        ):
            return

        from ..models.auth_roles import RoadMaintenanceAction
        from ..models.gis import RoadAssessment, RoadSegment, RoadWayMetadata
        from ..gis.constants import ROAD_IMPORTANCE_WEIGHTS
        from ..gis.mvt_service import invalidate_mvt_tile_cache
        from ..gis.national_overview import invalidate_activation_cache
        from ..gis.search_service import invalidate_search_cache
        from .auth_service import resolve_department_gis_scope

        dept = session.execute(
            select(Department).where(Department.department_id == department_id)
        ).scalar_one_or_none()
        allowed_ids: List[str] = []
        if dept is not None:
            scope = resolve_department_gis_scope(session, dept)
            allowed_ids = [str(r) for r in (scope.get("authorized_region_ids") or []) if r]

        stmt = (
            select(RoadSegment)
            .outerjoin(RoadWayMetadata, RoadSegment.primary_osm_way_id == RoadWayMetadata.osm_way_id)
            .where(
                RoadSegment.active.is_(True),
                or_(
                    RoadSegment.segment_id == raw_road,
                    RoadSegment.segment_key == raw_road.lower(),
                    RoadSegment.road_ref == raw_road,
                    RoadSegment.road_name == raw_road,
                    RoadWayMetadata.raw_ref == raw_road,
                ),
            )
        )
        if allowed_ids:
            stmt = stmt.where(
                or_(
                    RoadSegment.country_region_id.in_(allowed_ids),
                    RoadSegment.state_region_id.in_(allowed_ids),
                    RoadSegment.district_region_id.in_(allowed_ids),
                    RoadSegment.subdistrict_region_id.in_(allowed_ids),
                    RoadSegment.municipality_region_id.in_(allowed_ids),
                )
            )
        seg = session.execute(stmt.limit(1)).scalar_one_or_none()
        if seg is None:
            return

        record.calculated_priority = InspectionService._compute_inspection_priority(record)

        sev = (record.damage_severity or "").strip()
        is_unsafe = (record.safety_condition or "").strip() == "Unsafe"
        if not record.is_damage_present and not is_unsafe:
            new_cond = "green"
        elif sev in {"Critical", "Severe"} or is_unsafe:
            new_cond = "red"
        else:
            new_cond = "yellow"

        prio_map = {"Immediate": "critical", "High": "high", "Moderate": "medium", "Low": "low"}
        raw_prio = (record.recommended_priority or record.calculated_priority or "Moderate").strip()
        new_prio = prio_map.get(raw_prio, "medium")

        cond_weight = {"red": 1.0, "yellow": 0.6, "green": 0.15}[new_cond]
        importance = ROAD_IMPORTANCE_WEIGHTS.get(seg.highway, 0.35)
        prio_score = round((cond_weight * 60.0) + (importance * 25.0) + min(int(seg.report_count or 0) * 2.0, 15.0), 2)

        prev_cond, prev_prio = seg.condition, seg.maintenance_priority
        seg.condition = new_cond
        seg.assessment_status = "verified"
        seg.maintenance_priority = new_prio
        seg.maintenance_priority_score = prio_score
        seg.last_assessed_at = now_naive

        action_note = " | ".join(
            part
            for part in (
                f"Inspection {record.inspection_id}",
                record.proposed_maintenance_action,
                record.damage_remarks,
            )
            if part
        )[:2000]
        session.add(
            RoadMaintenanceAction(
                segment_id=seg.segment_id,
                actor_role="civil_engineer",
                actor_id=engineer_id,
                department_id=department_id,
                assigned_engineer_code=engineer_id,
                scheduled_date=(
                    record.proposed_maintenance_deadline.isoformat()
                    if record.proposed_maintenance_deadline
                    else None
                ),
                previous_condition=prev_cond,
                new_condition=new_cond,
                previous_priority=prev_prio,
                new_priority=new_prio,
                work_status="scheduled" if record.proposed_maintenance_deadline else "reported",
                inspection_notes=action_note or None,
                evidence_privacy_status="no_image",
                created_at=now_naive,
            )
        )
        session.add(
            RoadAssessment(
                segment_id=seg.segment_id,
                condition=new_cond,
                assessment_status="verified",
                evidence_count=max(1, int(seg.report_count or 0)),
                unique_damage_count=len(record.damage_types or []) or (1 if record.is_damage_present else 0),
                priority_score=prio_score,
                maintenance_priority=new_prio,
                algorithm_version="engineer_inspection_v1",
                assessed_at=now_naive,
            )
        )
        invalidate_mvt_tile_cache()
        invalidate_activation_cache()
        invalidate_search_cache()
