"""
Citizen Complaints, Attachments, Status History, Comments & Notifications service.

Integrates with existing SRAMS GIS (`match_report_to_segment`, `detect_duplicate_report`,
`process_image_privacy`) and AI damage detection (`detect_road_damage`) without duplicating
tables or inventing road IDs.
"""

import logging
import math
import os
import uuid
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PIL import Image, UnidentifiedImageError
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from ..database import Database
from ..gis.ai_damage_service import detect_road_damage
from ..gis.assessment_service import (
    compute_perceptual_digest,
    detect_duplicate_report,
    match_report_to_segment,
    process_image_privacy,
    recalculate_segment_assessment,
)
from ..models import (
    COMPLAINT_STATUS_ASSIGNED,
    COMPLAINT_STATUS_IN_PROGRESS,
    COMPLAINT_STATUS_REJECTED,
    COMPLAINT_STATUS_RESOLVED,
    COMPLAINT_STATUS_SUBMITTED,
    COMPLAINT_STATUS_UNDER_REVIEW,
    Citizen,
    CitizenNotification,
    CitizenReportAttachment,
    CitizenReportComment,
    CitizenReportStatusHistory,
    RoadCorridor,
    RoadSegment,
)
from ..models.gis import AiDetectionResult, CitizenReport, road_segment_load_options, safe_segment_road_id
from .id_generation_service import IST

logger = logging.getLogger("srams.citizen_complaints")

ALLOWED_CATEGORIES = {
    "pothole",
    "crack",
    "waterlogging",
    "surface_damage",
    "shoulder_erosion",
    "drainage_blockage",
    "signage_hazard",
    "other",
}

ALLOWED_COMPLAINT_STATUSES = {
    COMPLAINT_STATUS_SUBMITTED,
    COMPLAINT_STATUS_UNDER_REVIEW,
    COMPLAINT_STATUS_ASSIGNED,
    COMPLAINT_STATUS_IN_PROGRESS,
    COMPLAINT_STATUS_RESOLVED,
    COMPLAINT_STATUS_REJECTED,
}

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
IMAGE_FORMAT_SPEC = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
}


class CitizenServiceError(Exception):
    status = 500
    code = "CITIZEN_OPERATION_FAILED"
    message = "Unable to process your request right now. Please try again."

    def __init__(self, message: Optional[str] = None, fields: Optional[Dict[str, str]] = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.fields = fields or {}


class CitizenValidationError(CitizenServiceError):
    status = 400
    code = "VALIDATION_ERROR"
    message = "Please review the highlighted fields and try again."


class CitizenForbiddenError(CitizenServiceError):
    status = 403
    code = "FORBIDDEN"
    message = "You are not authorized to access this complaint."


class CitizenNotFoundError(CitizenServiceError):
    status = 404
    code = "NOT_FOUND"
    message = "Requested record was not found."


class CitizenUnavailableError(CitizenServiceError):
    status = 503
    code = "SERVICE_UNAVAILABLE"
    message = "Service is temporarily unavailable. Please try again."


def _safe_unlink(path: Path) -> None:
    try:
        if path.is_file():
            path.unlink()
    except OSError:
        logger.warning("Unable to delete attachment file %s", path)


def _sanitize_filename(filename: Optional[str]) -> str:
    raw = os.path.basename((filename or "").strip()) or "photo.jpg"
    cleaned = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in raw)
    return cleaned[:180] or "photo.jpg"


class CitizenService:
    def __init__(
        self,
        database: Database,
        *,
        upload_dir: str,
        privacy_storage_dir: str,
        ai_model_path: str = "",
        ai_enabled: bool = True,
        ai_confidence_threshold: float = 0.25,
        ai_iou_threshold: float = 0.45,
        max_attachments_per_report: int = 10,
        max_attachment_bytes: int = 5 * 1024 * 1024,
        gis_gps_max_accuracy_m: float = 50.0,
        gis_gps_match_max_distance_m: float = 35.0,
        gis_duplicate_radius_m: float = 15.0,
        clock: Optional[Callable[[], datetime]] = None,
    ):
        self._db = database
        self._upload_dir = Path(upload_dir).resolve()
        self._privacy_storage_dir = str(Path(privacy_storage_dir).resolve())
        self._ai_model_path = ai_model_path
        self._ai_enabled = ai_enabled
        self._ai_confidence_threshold = ai_confidence_threshold
        self._ai_iou_threshold = ai_iou_threshold
        self._max_attachments = max_attachments_per_report
        self._max_attachment_bytes = max_attachment_bytes
        self._gis_max_accuracy_m = gis_gps_max_accuracy_m
        self._gis_match_max_distance_m = gis_gps_match_max_distance_m
        self._gis_duplicate_radius_m = gis_duplicate_radius_m
        self._clock = clock or (lambda: datetime.now(IST))

    def _now_ist_naive(self) -> datetime:
        current = self._clock()
        aware = current.replace(tzinfo=IST) if current.tzinfo is None else current.astimezone(IST)
        return aware.replace(tzinfo=None)

    def _format_iso(self, dt: Optional[datetime]) -> Optional[str]:
        if dt is None:
            return None
        aware = dt.replace(tzinfo=IST) if dt.tzinfo is None else dt.astimezone(IST)
        return aware.isoformat()

    def _safe_attachment_disk_path(
        self, citizen_id: str, report_id: str, stored_filename: str
    ) -> Path:
        target = (self._upload_dir / citizen_id / report_id / stored_filename).resolve()
        if not str(target).startswith(str(self._upload_dir)):
            raise CitizenValidationError("Invalid attachment path.")
        return target

    def _validate_image_upload(
        self, filename: Optional[str], stream
    ) -> Tuple[bytes, str, str, str]:
        safe_name = _sanitize_filename(filename)
        _, ext = os.path.splitext(safe_name.lower())
        if ext not in ALLOWED_EXTENSIONS:
            raise CitizenValidationError(
                "Only JPG, JPEG, PNG, and WEBP image files are supported.",
                fields={"attachments": "Unsupported file format. Upload JPG, JPEG, PNG, or WEBP."},
            )
        raw_bytes = stream.read(self._max_attachment_bytes + 1)
        if not raw_bytes:
            raise CitizenValidationError(
                "Uploaded photograph file is empty.",
                fields={"attachments": "One or more selected files are empty."},
            )
        if len(raw_bytes) > self._max_attachment_bytes:
            max_mb = max(1, self._max_attachment_bytes // (1024 * 1024))
            raise CitizenValidationError(
                f"Each photograph must be {max_mb} MB or smaller.",
                fields={"attachments": f"Each photograph must not exceed {max_mb} MB."},
            )
        try:
            with Image.open(BytesIO(raw_bytes)) as probe:
                img_format = (probe.format or "").upper()
                probe.verify()
            with Image.open(BytesIO(raw_bytes)) as img:
                width, height = img.size
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise CitizenValidationError(
                "One or more uploaded files are not valid images.",
                fields={"attachments": "Upload valid JPG, JPEG, PNG, or WEBP photographs only."},
            ) from exc

        if img_format not in IMAGE_FORMAT_SPEC or width <= 0 or height <= 0:
            raise CitizenValidationError(
                "Only JPG, JPEG, PNG, and WEBP image files are supported.",
                fields={"attachments": "Unsupported image content."},
            )
        canonical_ext, mime_type = IMAGE_FORMAT_SPEC[img_format]
        return raw_bytes, safe_name, mime_type, canonical_ext

    def _serialize_report(
        self,
        session,
        report: CitizenReport,
        *,
        include_details: bool = False,
    ) -> Dict[str, object]:
        road_name = None
        if report.segment_id:
            seg = session.execute(
                select(RoadSegment)
                .options(*road_segment_load_options(session))
                .where(RoadSegment.segment_id == report.segment_id)
            ).scalar_one_or_none()
            if seg is not None:
                road_name = seg.road_name
        elif report.road_id:
            corridor = session.get(RoadCorridor, report.road_id)
            if corridor is not None:
                road_name = corridor.road_name

        attachments = session.execute(
            select(CitizenReportAttachment)
            .where(CitizenReportAttachment.report_id == report.report_id)
            .order_by(CitizenReportAttachment.uploaded_at.asc())
        ).scalars().all()

        payload: Dict[str, object] = {
            "report_id": report.report_id,
            "citizen_id": report.citizen_id,
            "title": report.title or "",
            "category": report.category or "other",
            "description": report.description or "",
            "latitude": report.latitude,
            "longitude": report.longitude,
            "location_accuracy_m": report.location_accuracy_m,
            "road_id": report.road_id,
            "segment_id": report.segment_id,
            "road_name": road_name,
            "matching_status": report.matching_status,
            "match_distance_m": report.match_distance_m,
            "processing_status": report.processing_status,
            "complaint_status": report.complaint_status,
            "privacy_status": report.privacy_status,
            "attachment_count": len(attachments),
            "submitted_at": self._format_iso(report.submitted_at),
            "updated_at": self._format_iso(report.updated_at),
        }

        if include_details:
            payload["attachments"] = [
                {
                    "attachment_id": att.attachment_id,
                    "original_filename": att.original_filename,
                    "mime_type": att.mime_type,
                    "file_size_bytes": att.file_size_bytes,
                    "uploaded_at": self._format_iso(att.uploaded_at),
                    "url": f"/api/citizen/complaints/{report.report_id}/attachments/{att.attachment_id}",
                }
                for att in attachments
            ]
            history_rows = session.execute(
                select(CitizenReportStatusHistory)
                .where(CitizenReportStatusHistory.report_id == report.report_id)
                .order_by(CitizenReportStatusHistory.changed_at.asc())
            ).scalars().all()
            payload["status_history"] = [
                {
                    "history_id": h.history_id,
                    "previous_status": h.previous_status,
                    "new_status": h.new_status,
                    "changed_by_type": h.changed_by_type,
                    "changed_by_id": h.changed_by_id,
                    "changed_at": self._format_iso(h.changed_at),
                    "remarks": h.remarks or "",
                }
                for h in history_rows
            ]
            comment_rows = session.execute(
                select(CitizenReportComment)
                .where(CitizenReportComment.report_id == report.report_id)
                .order_by(CitizenReportComment.created_at.asc())
            ).scalars().all()
            payload["comments"] = [
                {
                    "comment_id": c.comment_id,
                    "author_type": c.author_type,
                    "author_id": c.author_id,
                    "author_name": c.author_name,
                    "message": c.message,
                    "created_at": self._format_iso(c.created_at),
                }
                for c in comment_rows
            ]
            ai_rows = session.execute(
                select(AiDetectionResult)
                .where(AiDetectionResult.report_id == report.report_id)
                .order_by(AiDetectionResult.created_at.asc())
            ).scalars().all()
            payload["ai_detections"] = []
            for d in ai_rows:
                bbox_parsed = None
                if d.bounding_box:
                    try:
                        import json as _json
                        bbox_parsed = _json.loads(d.bounding_box)
                    except Exception:
                        bbox_parsed = d.bounding_box
                payload["ai_detections"].append(
                    {
                        "detection_id": d.detection_id,
                        "attachment_id": getattr(d, "attachment_id", None),
                        "image_location": getattr(d, "image_location", None),
                        "segment_id": getattr(d, "segment_id", None),
                        "latitude": getattr(d, "latitude", None),
                        "longitude": getattr(d, "longitude", None),
                        "class_id": getattr(d, "class_id", None),
                        "damage_type": d.damage_type,
                        "severity": d.severity,
                        "severity_score": getattr(d, "severity_score", None),
                        "extent": getattr(d, "extent", None),
                        "area_percentage": getattr(d, "area_percentage", None),
                        "confidence": d.confidence,
                        "bounding_box": bbox_parsed,
                        "model_version": d.model_version,
                        "created_at": self._format_iso(d.created_at),
                        "official_confirmation_required": True,
                    }
                )
        return payload

    def _add_notification(
        self,
        session,
        *,
        citizen_id: str,
        report_id: Optional[str],
        notification_type: str,
        title: str,
        message: str,
    ) -> CitizenNotification:
        now = self._now_ist_naive()
        note = CitizenNotification(
            notification_id=str(uuid.uuid4()),
            citizen_id=citizen_id,
            report_id=report_id,
            notification_type=notification_type,
            title=title[:160],
            message=message,
            action_url=f"/citizen/complaints/{report_id}" if report_id else "/citizen/dashboard",
            is_read=False,
            created_at=now,
        )
        session.add(note)
        return note

    def submit_complaint(
        self,
        citizen_id: str,
        payload: dict,
        files: Optional[list] = None,
    ) -> Dict[str, object]:
        if not isinstance(payload, dict):
            raise CitizenValidationError("Invalid complaint payload.")

        errors: Dict[str, str] = {}
        title = str(payload.get("title") or "").strip()
        description = str(payload.get("description") or "").strip()
        category = str(payload.get("category") or "pothole").strip().lower()

        if len(title) < 4 or len(title) > 200:
            errors["title"] = "Complaint title must be between 4 and 200 characters."
        if len(description) < 10 or len(description) > 2000:
            errors["description"] = "Description must be between 10 and 2000 characters."
        if category not in ALLOWED_CATEGORIES:
            errors["category"] = "Select a valid complaint category."

        try:
            latitude = float(payload.get("latitude"))
            longitude = float(payload.get("longitude"))
            if not (
                math.isfinite(latitude)
                and math.isfinite(longitude)
                and -90.0 <= latitude <= 90.0
                and -180.0 <= longitude <= 180.0
            ):
                raise ValueError
        except (TypeError, ValueError):
            errors["location"] = "Valid WGS84 latitude and longitude are required."
            latitude, longitude = 0.0, 0.0

        accuracy = None
        if payload.get("location_accuracy_m") not in (None, ""):
            try:
                accuracy = float(payload.get("location_accuracy_m"))
                if not math.isfinite(accuracy) or accuracy < 0:
                    raise ValueError
            except (TypeError, ValueError):
                errors["location_accuracy_m"] = "Location accuracy must be a non-negative number."

        if errors:
            raise CitizenValidationError(fields=errors)

        valid_files = [f for f in (files or []) if f is not None and getattr(f, "filename", "")]
        if len(valid_files) > self._max_attachments:
            raise CitizenValidationError(
                f"A maximum of {self._max_attachments} photographs can be attached.",
                fields={"attachments": f"Maximum {self._max_attachments} photographs allowed."},
            )
        parsed_files = [
            self._validate_image_upload(getattr(f, "filename", None), f.stream)
            for f in valid_files
        ]

        now = self._now_ist_naive()
        written_paths: List[Path] = []
        report_id = str(uuid.uuid4())

        try:
            with self._db.session() as session, session.begin():
                citizen = session.get(Citizen, citizen_id)
                if citizen is None:
                    raise CitizenForbiddenError("Citizen account could not be verified.")

                dialect_name = session.get_bind().dialect.name
                match = match_report_to_segment(
                    session=session,
                    dialect_name=dialect_name,
                    latitude=latitude,
                    longitude=longitude,
                    location_accuracy_m=accuracy,
                    camera_bearing_deg=None,
                    max_accuracy_m=self._gis_max_accuracy_m,
                    max_match_distance_m=self._gis_match_max_distance_m,
                )

                matched_segment_id = match.get("segment_id")
                matched_road_id: Optional[str] = None
                if matched_segment_id:
                    seg = session.execute(
                        select(RoadSegment)
                        .options(*road_segment_load_options(session))
                        .where(RoadSegment.segment_id == matched_segment_id)
                    ).scalar_one_or_none()
                    if seg is not None:
                        matched_road_id = safe_segment_road_id(seg)

                first_bytes = parsed_files[0][0] if parsed_files else None
                phash = compute_perceptual_digest(first_bytes)
                dup_group_id, dup_of_id = detect_duplicate_report(
                    session=session,
                    latitude=latitude,
                    longitude=longitude,
                    segment_id=matched_segment_id,
                    captured_at=now,
                    perceptual_hash=phash,
                    radius_m=self._gis_duplicate_radius_m,
                )

                report = CitizenReport(
                    report_id=report_id,
                    citizen_id=citizen_id,
                    segment_id=matched_segment_id,
                    road_id=matched_road_id,
                    title=title,
                    category=category,
                    description=description,
                    latitude=latitude,
                    longitude=longitude,
                    location_accuracy_m=accuracy,
                    submitted_at=now,
                    updated_at=now,
                    perceptual_hash=phash,
                    processing_status="received",
                    complaint_status=COMPLAINT_STATUS_SUBMITTED,
                    matching_status=str(match.get("status") or "unmatched"),
                    match_distance_m=match.get("distance_m"),
                    duplicate_group_id=dup_group_id,
                    duplicate_of_report_id=dup_of_id,
                    privacy_status="pending" if first_bytes else "not_applicable",
                )
                session.add(report)
                session.flush()

                saved_attachments: List[Tuple[str, str, bytes]] = []
                for raw_bytes, safe_name, mime_type, canonical_ext in parsed_files:
                    att_id = str(uuid.uuid4())
                    stored_name = f"{att_id}{canonical_ext}"
                    disk_path = self._safe_attachment_disk_path(citizen_id, report_id, stored_name)
                    disk_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(disk_path, "wb") as fh:
                        fh.write(raw_bytes)
                    written_paths.append(disk_path)
                    rel_path = f"{citizen_id}/{report_id}/{stored_name}"
                    session.add(
                        CitizenReportAttachment(
                            attachment_id=att_id,
                            report_id=report_id,
                            file_path=rel_path,
                            original_filename=safe_name,
                            mime_type=mime_type,
                            file_size_bytes=len(raw_bytes),
                            uploaded_at=now,
                        )
                    )
                    saved_attachments.append((att_id, rel_path, raw_bytes))

                if first_bytes is not None:
                    priv_rec = process_image_privacy(
                        session=session,
                        report_id=report_id,
                        storage_root=self._privacy_storage_dir,
                        image_bytes=first_bytes,
                    )
                    report.original_image_storage_key = priv_rec.original_key
                    report.processed_image_storage_key = priv_rec.redacted_key
                    report.privacy_status = priv_rec.status

                    if priv_rec.status != "failed":
                        any_completed = False
                        for att_id, rel_path, att_bytes in saved_attachments:
                            ai_out = detect_road_damage(
                                att_bytes,
                                model_path=self._ai_model_path,
                                enabled=self._ai_enabled,
                                conf_threshold=self._ai_confidence_threshold,
                                iou_threshold=self._ai_iou_threshold,
                            )
                            detections_list = getattr(ai_out, "detections", None) or []
                            ai_status = getattr(ai_out, "status", "unavailable")
                            if ai_status in {"completed", "no_damage_detected"}:
                                any_completed = True
                            ai_version = str(getattr(ai_out, "model_version", "v1") or "v1")[:32]
                            for det in detections_list:
                                dmg = det.get("damage_type") if isinstance(det, dict) else getattr(det, "damage_type", "unknown")
                                sev = det.get("severity") if isinstance(det, dict) else getattr(det, "severity", "Medium")
                                conf = det.get("confidence") if isinstance(det, dict) else getattr(det, "confidence", 0.0)
                                bbox_str = (
                                    det.get("bounding_box")
                                    if isinstance(det, dict)
                                    else (det.to_bbox_json() if hasattr(det, "to_bbox_json") else getattr(det, "bounding_box", None))
                                )
                                session.add(
                                    AiDetectionResult(
                                        report_id=report_id,
                                        attachment_id=att_id,
                                        image_location=rel_path,
                                        segment_id=matched_segment_id,
                                        latitude=latitude,
                                        longitude=longitude,
                                        damage_type=str(dmg or "unknown")[:64],
                                        class_id=det.get("class_id") if isinstance(det, dict) else getattr(det, "class_id", None),
                                        severity=str(sev or "Medium")[:32],
                                        confidence=float(conf or 0.0),
                                        bounding_box=str(bbox_str or "") or None,
                                        area_percentage=det.get("area_percentage") if isinstance(det, dict) else getattr(det, "area_percentage", None),
                                        extent=det.get("extent") if isinstance(det, dict) else getattr(det, "extent", None),
                                        severity_score=det.get("severity_score") if isinstance(det, dict) else getattr(det, "severity_score", None),
                                        model_version=ai_version,
                                    )
                                )
                        report.processing_status = "ai_processed" if any_completed else "received"

                if matched_segment_id:
                    seg_obj = session.get(RoadSegment, matched_segment_id)
                    if seg_obj is not None:
                        recalculate_segment_assessment(session, seg_obj)

                session.add(
                    CitizenReportStatusHistory(
                        history_id=str(uuid.uuid4()),
                        report_id=report_id,
                        previous_status=None,
                        new_status=COMPLAINT_STATUS_SUBMITTED,
                        changed_by_type="CITIZEN",
                        changed_by_id=citizen_id,
                        changed_at=now,
                        remarks="Complaint submitted by citizen.",
                    )
                )

                self._add_notification(
                    session,
                    citizen_id=citizen_id,
                    report_id=report_id,
                    notification_type="COMPLAINT_SUBMITTED",
                    title="Complaint submitted successfully",
                    message=f"Your road complaint '{title}' has been registered and queued for review.",
                )

                session.flush()
                return self._serialize_report(session, report, include_details=True)

        except CitizenServiceError:
            for p in written_paths:
                _safe_unlink(p)
            raise
        except SQLAlchemyError as exc:
            for p in written_paths:
                _safe_unlink(p)
            logger.exception("Database error submitting citizen complaint")
            raise CitizenUnavailableError() from exc

    def list_complaints(
        self, citizen_id: str, status_filter: Optional[str] = None
    ) -> List[Dict[str, object]]:
        try:
            with self._db.session() as session:
                stmt = (
                    select(CitizenReport)
                    .where(CitizenReport.citizen_id == citizen_id)
                    .order_by(CitizenReport.submitted_at.desc())
                )
                if status_filter:
                    stmt = stmt.where(
                        CitizenReport.complaint_status == status_filter.strip().upper()
                    )
                rows = session.execute(stmt).scalars().all()
                return [self._serialize_report(session, r, include_details=False) for r in rows]
        except SQLAlchemyError as exc:
            logger.exception("Database error listing citizen complaints")
            raise CitizenUnavailableError() from exc

    def _load_owned_report(self, session, citizen_id: str, report_id: str) -> CitizenReport:
        report = session.get(CitizenReport, report_id)
        if report is None:
            raise CitizenNotFoundError("Complaint not found.")
        if report.citizen_id != citizen_id:
            raise CitizenForbiddenError()
        return report

    def get_complaint_detail(self, citizen_id: str, report_id: str) -> Dict[str, object]:
        try:
            with self._db.session() as session:
                report = self._load_owned_report(session, citizen_id, report_id)
                return self._serialize_report(session, report, include_details=True)
        except CitizenServiceError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error loading complaint detail")
            raise CitizenUnavailableError() from exc

    def upload_attachments(
        self, citizen_id: str, report_id: str, files: list
    ) -> Dict[str, object]:
        valid_files = [f for f in (files or []) if f is not None and getattr(f, "filename", "")]
        if not valid_files:
            raise CitizenValidationError(
                "Please select at least one photograph to upload.",
                fields={"attachments": "Select at least one image file."},
            )
        parsed_files = [
            self._validate_image_upload(getattr(f, "filename", None), f.stream)
            for f in valid_files
        ]

        now = self._now_ist_naive()
        written_paths: List[Path] = []
        try:
            with self._db.session() as session, session.begin():
                report = self._load_owned_report(session, citizen_id, report_id)
                existing_count = len(
                    session.execute(
                        select(CitizenReportAttachment.attachment_id).where(
                            CitizenReportAttachment.report_id == report_id
                        )
                    ).all()
                )
                if existing_count + len(parsed_files) > self._max_attachments:
                    raise CitizenValidationError(
                        f"A maximum of {self._max_attachments} photographs can be attached.",
                        fields={"attachments": f"Maximum {self._max_attachments} photographs allowed."},
                    )

                for raw_bytes, safe_name, mime_type, canonical_ext in parsed_files:
                    att_id = str(uuid.uuid4())
                    stored_name = f"{att_id}{canonical_ext}"
                    disk_path = self._safe_attachment_disk_path(citizen_id, report_id, stored_name)
                    disk_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(disk_path, "wb") as fh:
                        fh.write(raw_bytes)
                    written_paths.append(disk_path)
                    rel_path = f"{citizen_id}/{report_id}/{stored_name}"
                    session.add(
                        CitizenReportAttachment(
                            attachment_id=att_id,
                            report_id=report_id,
                            file_path=rel_path,
                            original_filename=safe_name,
                            mime_type=mime_type,
                            file_size_bytes=len(raw_bytes),
                            uploaded_at=now,
                        )
                    )

                report.updated_at = now
                session.flush()
                return self._serialize_report(session, report, include_details=True)
        except CitizenServiceError:
            for p in written_paths:
                _safe_unlink(p)
            raise
        except SQLAlchemyError as exc:
            for p in written_paths:
                _safe_unlink(p)
            logger.exception("Database error uploading complaint attachments")
            raise CitizenUnavailableError() from exc

    def get_attachment_file(
        self, citizen_id: str, report_id: str, attachment_id: str
    ) -> Tuple[Path, str, str]:
        try:
            with self._db.session() as session:
                self._load_owned_report(session, citizen_id, report_id)
                att = session.get(CitizenReportAttachment, attachment_id)
                if att is None or att.report_id != report_id:
                    raise CitizenNotFoundError("Attachment not found.")
                disk_path = (self._upload_dir / att.file_path).resolve()
                if not str(disk_path).startswith(str(self._upload_dir)) or not disk_path.is_file():
                    raise CitizenNotFoundError("Attachment file not found.")
                return disk_path, att.mime_type, att.original_filename
        except CitizenServiceError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error reading complaint attachment")
            raise CitizenUnavailableError() from exc

    def add_comment(
        self, citizen_id: str, citizen_name: str, report_id: str, payload: dict
    ) -> Dict[str, object]:
        message = str((payload or {}).get("message") or "").strip()
        if len(message) < 2 or len(message) > 2000:
            raise CitizenValidationError(
                "Comment must be between 2 and 2000 characters.",
                fields={"message": "Enter a comment between 2 and 2000 characters."},
            )
        now = self._now_ist_naive()
        try:
            with self._db.session() as session, session.begin():
                report = self._load_owned_report(session, citizen_id, report_id)
                comment = CitizenReportComment(
                    comment_id=str(uuid.uuid4()),
                    report_id=report_id,
                    author_type="CITIZEN",
                    author_id=citizen_id,
                    author_name=citizen_name,
                    message=message,
                    created_at=now,
                )
                session.add(comment)
                report.updated_at = now
                session.flush()
                return {
                    "comment_id": comment.comment_id,
                    "author_type": comment.author_type,
                    "author_id": comment.author_id,
                    "author_name": comment.author_name,
                    "message": comment.message,
                    "created_at": self._format_iso(comment.created_at),
                }
        except CitizenServiceError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error adding complaint comment")
            raise CitizenUnavailableError() from exc

    def list_notifications(self, citizen_id: str) -> Dict[str, object]:
        try:
            with self._db.session() as session:
                rows = session.execute(
                    select(CitizenNotification)
                    .where(CitizenNotification.citizen_id == citizen_id)
                    .order_by(CitizenNotification.created_at.desc())
                ).scalars().all()
                items = [
                    {
                        "notification_id": n.notification_id,
                        "report_id": n.report_id,
                        "notification_type": n.notification_type,
                        "title": n.title,
                        "message": n.message,
                        "action_url": n.action_url,
                        "is_read": bool(n.is_read),
                        "created_at": self._format_iso(n.created_at),
                        "read_at": self._format_iso(n.read_at),
                    }
                    for n in rows
                ]
                unread_count = sum(1 for item in items if not item["is_read"])
                return {"notifications": items, "unread_count": unread_count}
        except SQLAlchemyError as exc:
            logger.exception("Database error listing citizen notifications")
            raise CitizenUnavailableError() from exc

    def mark_notification_read(self, citizen_id: str, notification_id: str) -> Dict[str, object]:
        now = self._now_ist_naive()
        try:
            with self._db.session() as session, session.begin():
                note = session.get(CitizenNotification, notification_id)
                if note is None:
                    raise CitizenNotFoundError("Notification not found.")
                if note.citizen_id != citizen_id:
                    raise CitizenForbiddenError()
                if not note.is_read:
                    note.is_read = True
                    note.read_at = now
                session.flush()
                return {
                    "notification_id": note.notification_id,
                    "is_read": True,
                    "read_at": self._format_iso(note.read_at),
                }
        except CitizenServiceError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error marking citizen notification read")
            raise CitizenUnavailableError() from exc

    def mark_all_notifications_read(self, citizen_id: str) -> int:
        now = self._now_ist_naive()
        try:
            with self._db.session() as session, session.begin():
                res = session.execute(
                    update(CitizenNotification)
                    .where(
                        CitizenNotification.citizen_id == citizen_id,
                        CitizenNotification.is_read.is_(False),
                    )
                    .values(is_read=True, read_at=now)
                )
                return int(res.rowcount or 0)
        except SQLAlchemyError as exc:
            logger.exception("Database error marking all citizen notifications read")
            raise CitizenUnavailableError() from exc

    def update_complaint_status_by_staff(
        self,
        *,
        report_id: str,
        new_status: str,
        actor_type: str,
        actor_id: str,
        remarks: Optional[str] = None,
    ) -> Dict[str, object]:
        normalized = str(new_status or "").strip().upper()
        if normalized not in ALLOWED_COMPLAINT_STATUSES:
            raise CitizenValidationError(
                "Invalid complaint status.",
                fields={"complaint_status": "Unsupported complaint status."},
            )
        now = self._now_ist_naive()
        try:
            with self._db.session() as session, session.begin():
                report = session.get(CitizenReport, report_id)
                if report is None:
                    raise CitizenNotFoundError("Complaint not found.")
                prev = report.complaint_status
                report.complaint_status = normalized
                report.updated_at = now
                session.add(
                    CitizenReportStatusHistory(
                        history_id=str(uuid.uuid4()),
                        report_id=report_id,
                        previous_status=prev,
                        new_status=normalized,
                        changed_by_type=actor_type,
                        changed_by_id=actor_id,
                        changed_at=now,
                        remarks=(remarks or "").strip() or None,
                    )
                )
                if report.citizen_id:
                    self._add_notification(
                        session,
                        citizen_id=report.citizen_id,
                        report_id=report_id,
                        notification_type=f"COMPLAINT_{normalized}",
                        title=f"Complaint status updated to {normalized.replace('_', ' ').title()}",
                        message=(remarks or "").strip()
                        or f"Your complaint status changed from {prev} to {normalized}.",
                    )
                session.flush()
                return self._serialize_report(session, report, include_details=True)
        except CitizenServiceError:
            raise
        except SQLAlchemyError as exc:
            logger.exception("Database error updating complaint status")
            raise CitizenUnavailableError() from exc
