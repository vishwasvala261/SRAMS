"""
Citizen report matching, duplicate report grouping, image privacy redaction,
road physical condition aggregation, and maintenance priority computation.
"""

import hashlib
import json
import math
import os
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from shapely import wkt as shapely_wkt
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.gis import (
    AiDetectionResult,
    CitizenReport,
    ImagePrivacyRecord,
    RoadAssessment,
    RoadSegment,
)
from ..models.gis_types import bbox_filter_clause
from .constants import (
    ASSESSMENT_ALGORITHM_VERSION,
    ASSESSMENT_INSUFFICIENT,
    ASSESSMENT_UNVERIFIED,
    ASSESSMENT_VERIFIED,
    CONDITION_GREEN,
    CONDITION_GREY,
    CONDITION_RED,
    CONDITION_YELLOW,
    PRIORITY_CRITICAL,
    PRIORITY_HIGH,
    PRIORITY_LOW,
    PRIORITY_MEDIUM,
    PRIORITY_UNASSESSED,
    PRIVACY_PROCESSOR_VERSION,
    ROAD_IMPORTANCE_WEIGHTS,
)
from .geometry_utils import haversine_distance_m, local_bearing_deg, point_to_line_distance_m

SEVERITY_SCORES = {"low": 1.0, "moderate": 2.0, "medium": 2.0, "high": 3.0, "severe": 3.5, "critical": 4.0}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _degree_buffer(radius_m: float, lat: float) -> Tuple[float, float]:
    dlat = radius_m / 111320.0
    cos_lat = max(0.2, math.cos(math.radians(lat)))
    dlon = radius_m / (111320.0 * cos_lat)
    return dlon, dlat


def match_report_to_segment(
    session: Session,
    dialect_name: str,
    latitude: float,
    longitude: float,
    location_accuracy_m: Optional[float] = None,
    camera_bearing_deg: Optional[float] = None,
    max_accuracy_m: float = 50.0,
    search_radius_m: float = 50.0,
    max_match_distance_m: float = 35.0,
) -> Dict[str, object]:
    """
    Match a GPS report to the best nearby active road segment without forcing bad matches.
    Bearing is used strictly as supporting ranking evidence.
    """
    if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
        return {"status": "unmatched_invalid_gps", "segment_id": None, "distance_m": None}

    if location_accuracy_m is not None:
        if location_accuracy_m < 0.0 or not math.isfinite(location_accuracy_m):
            return {"status": "unmatched_invalid_accuracy", "segment_id": None, "distance_m": None}
        if location_accuracy_m > max_accuracy_m:
            return {"status": "unmatched_low_accuracy", "segment_id": None, "distance_m": None}

    dlon, dlat = _degree_buffer(search_radius_m, latitude)
    stmt = select(RoadSegment).where(
        RoadSegment.active.is_(True),
        RoadSegment.network_layer == "motorable",
        bbox_filter_clause(
            RoadSegment,
            longitude - dlon,
            latitude - dlat,
            longitude + dlon,
            latitude + dlat,
            dialect_name,
        ),
    )
    candidates = session.execute(stmt).scalars().all()
    if not candidates:
        return {"status": "unmatched_no_road", "segment_id": None, "distance_m": None}

    scored: List[Tuple[float, float, RoadSegment]] = []
    for seg in candidates:
        try:
            line = shapely_wkt.loads(seg.geometry)
            dist_m = point_to_line_distance_m(longitude, latitude, line)
        except Exception:
            continue
        if dist_m > max_match_distance_m:
            continue

        # Score combines metric distance and optional bearing alignment
        score = dist_m
        if camera_bearing_deg is not None:
            seg_bearing = local_bearing_deg(line)
            diff = abs((camera_bearing_deg - seg_bearing + 180.0) % 360.0 - 180.0)
            bidirectional_diff = min(diff, abs(180.0 - diff))
            score += bidirectional_diff * 0.05  # mild tie-breaker only
        scored.append((score, dist_m, seg))

    if not scored:
        return {"status": "unmatched_too_far", "segment_id": None, "distance_m": None}

    scored.sort(key=lambda item: item[0])
    best_score, best_dist, best_seg = scored[0]
    if len(scored) > 1:
        second_score, second_dist, _ = scored[1]
        # Ambiguous only when two segments are practically equidistant and close
        if abs(second_dist - best_dist) < 1.5 and best_dist > 5.0 and abs(second_score - best_score) < 1.0:
            return {"status": "unmatched_ambiguous", "segment_id": None, "distance_m": round(best_dist, 2)}

    return {
        "status": "matched",
        "segment_id": best_seg.segment_id,
        "distance_m": round(best_dist, 2),
    }


def detect_duplicate_report(
    session: Session,
    latitude: float,
    longitude: float,
    segment_id: Optional[str],
    captured_at: Optional[datetime],
    perceptual_hash: Optional[str] = None,
    radius_m: float = 25.0,
    max_time_delta_seconds: int = 7 * 86400,
) -> Tuple[str, Optional[str]]:
    """
    Group corroborating reports without discarding submissions or inflating unique damage counts.
    Returns `(duplicate_group_id, duplicate_of_report_id)`.
    """
    dlon, dlat = _degree_buffer(radius_m, latitude)
    stmt = select(CitizenReport).where(
        CitizenReport.latitude.between(latitude - dlat, latitude + dlat),
        CitizenReport.longitude.between(longitude - dlon, longitude + dlon),
    )
    if segment_id:
        stmt = stmt.where(
            (CitizenReport.segment_id == segment_id) | (CitizenReport.segment_id.is_(None))
        )

    nearby = session.execute(stmt.order_by(CitizenReport.submitted_at.asc())).scalars().all()
    for old in nearby:
        dist = haversine_distance_m(longitude, latitude, old.longitude, old.latitude)
        if dist > radius_m:
            continue
        if captured_at and old.captured_at:
            if abs((captured_at - old.captured_at).total_seconds()) > max_time_delta_seconds:
                continue
        if perceptual_hash and old.perceptual_hash:
            if perceptual_hash != old.perceptual_hash and dist > 10.0:
                continue
        group_id = old.duplicate_group_id or old.report_id
        return group_id, old.report_id

    return str(uuid.uuid4()), None


def process_image_privacy(
    session: Session,
    report_id: str,
    storage_root: str,
    image_bytes: Optional[bytes],
    simulate_failure: bool = False,
) -> ImagePrivacyRecord:
    """
    Store the original image privately and produce a redacted preview copy.
    Fails closed: if privacy processing fails, `redacted_key` remains `None` and status='failed'
    so the original unredacted image is NEVER exposed.
    """
    priv_dir = os.path.join(storage_root, "private_originals")
    redacted_dir = os.path.join(storage_root, "redacted_previews")
    os.makedirs(priv_dir, exist_ok=True)
    os.makedirs(redacted_dir, exist_ok=True)

    if not image_bytes:
        rec = ImagePrivacyRecord(
            report_id=report_id,
            processor_version=PRIVACY_PROCESSOR_VERSION,
            status="no_image",
            redaction_applied=False,
        )
        session.add(rec)
        return rec

    orig_key = f"private_originals/{report_id}.bin"
    orig_path = os.path.join(storage_root, orig_key)
    with open(orig_path, "wb") as fh:
        fh.write(image_bytes)

    from .privacy_service import sanitize_and_redact_image

    out = sanitize_and_redact_image(image_bytes, simulate_failure=simulate_failure)
    redacted_key: Optional[str] = None
    if out.status == "redacted" and out.redacted_jpeg_bytes:
        redacted_key = f"redacted_previews/{report_id}.jpg"
        redacted_path = os.path.join(storage_root, redacted_key)
        with open(redacted_path, "wb") as rfh:
            rfh.write(out.redacted_jpeg_bytes)

    rec = ImagePrivacyRecord(
        report_id=report_id,
        processor_version=PRIVACY_PROCESSOR_VERSION,
        faces_detected=int(out.faces_detected),
        plates_detected=int(out.plates_detected),
        redaction_applied=bool(out.redaction_applied),
        status=out.status,
        original_key=orig_key,
        redacted_key=redacted_key,
    )
    session.add(rec)
    return rec


def compute_perceptual_digest(image_bytes: Optional[bytes]) -> Optional[str]:
    if not image_bytes:
        return None
    return hashlib.sha256(image_bytes).hexdigest()[:32]


def recalculate_segment_assessment(session: Session, segment: RoadSegment) -> RoadAssessment:
    """
    Aggregate unique issue evidence & verified AI detection results to update a segment's
    physical condition (`green|yellow|red|grey`) and separate maintenance priority.
    """
    reports = (
        session.execute(
            select(CitizenReport).where(CitizenReport.segment_id == segment.segment_id)
        )
        .scalars()
        .all()
    )
    segment.report_count = len(reports)

    if not reports:
        segment.condition = CONDITION_GREY
        segment.assessment_status = ASSESSMENT_UNVERIFIED
        segment.maintenance_priority = PRIORITY_UNASSESSED
        segment.maintenance_priority_score = None
        assessment = RoadAssessment(
            segment_id=segment.segment_id,
            condition=CONDITION_GREY,
            assessment_status=ASSESSMENT_UNVERIFIED,
            evidence_count=0,
            unique_damage_count=0,
            priority_score=None,
            maintenance_priority=PRIORITY_UNASSESSED,
            algorithm_version=ASSESSMENT_ALGORITHM_VERSION,
        )
        session.add(assessment)
        return assessment

    report_ids = [r.report_id for r in reports]
    detections = (
        session.execute(
            select(AiDetectionResult).where(AiDetectionResult.report_id.in_(report_ids))
        )
        .scalars()
        .all()
    )
    if not detections:
        segment.condition = CONDITION_GREY
        segment.assessment_status = ASSESSMENT_INSUFFICIENT
        segment.maintenance_priority = PRIORITY_UNASSESSED
        segment.maintenance_priority_score = None
        assessment = RoadAssessment(
            segment_id=segment.segment_id,
            condition=CONDITION_GREY,
            assessment_status=ASSESSMENT_INSUFFICIENT,
            evidence_count=len(reports),
            unique_damage_count=0,
            priority_score=None,
            maintenance_priority=PRIORITY_UNASSESSED,
            algorithm_version=ASSESSMENT_ALGORITHM_VERSION,
        )
        session.add(assessment)
        return assessment

    # Deduplicate detections by issue group so corroborating reports do not inflate counts
    report_to_group = {r.report_id: (r.duplicate_group_id or r.report_id) for r in reports}
    unique_groups: Dict[str, List[AiDetectionResult]] = {}
    for det in detections:
        grp = report_to_group.get(det.report_id, det.report_id)
        unique_groups.setdefault(grp, []).append(det)

    max_sev_score = 0.0
    total_weighted = 0.0
    valid_groups = 0
    for grp_dets in unique_groups.values():
        best_det = max(
            grp_dets,
            key=lambda d: SEVERITY_SCORES.get(d.severity.lower(), 1.0) * float(d.confidence),
        )
        if float(best_det.confidence) < 0.35:
            continue
        valid_groups += 1
        sev_val = SEVERITY_SCORES.get(best_det.severity.lower(), 1.0)
        max_sev_score = max(max_sev_score, sev_val)
        total_weighted += sev_val * float(best_det.confidence)

    if valid_groups == 0:
        condition = CONDITION_GREY
        status = ASSESSMENT_INSUFFICIENT
        priority = PRIORITY_UNASSESSED
        priority_score = None
    else:
        avg_weighted = total_weighted / valid_groups
        if max_sev_score >= 3.0 or avg_weighted >= 2.2:
            condition = CONDITION_RED
        elif max_sev_score >= 1.8 or avg_weighted >= 1.2:
            condition = CONDITION_YELLOW
        else:
            condition = CONDITION_GREEN
        status = ASSESSMENT_VERIFIED

        importance = ROAD_IMPORTANCE_WEIGHTS.get(segment.highway, 0.35)
        cond_weight = {CONDITION_RED: 1.0, CONDITION_YELLOW: 0.6, CONDITION_GREEN: 0.15}[condition]
        priority_score = round((cond_weight * 60.0) + (importance * 25.0) + min(valid_groups * 5.0, 15.0), 2)
        if priority_score >= 75.0:
            priority = PRIORITY_CRITICAL
        elif priority_score >= 55.0:
            priority = PRIORITY_HIGH
        elif priority_score >= 30.0:
            priority = PRIORITY_MEDIUM
        else:
            priority = PRIORITY_LOW

    now = _utc_now()
    segment.condition = condition
    segment.assessment_status = status
    segment.last_assessed_at = now
    segment.maintenance_priority = priority
    segment.maintenance_priority_score = priority_score

    assessment = RoadAssessment(
        segment_id=segment.segment_id,
        condition=condition,
        assessment_status=status,
        evidence_count=len(reports),
        unique_damage_count=valid_groups,
        priority_score=priority_score,
        maintenance_priority=priority,
        algorithm_version=ASSESSMENT_ALGORITHM_VERSION,
        assessed_at=now,
    )
    session.add(assessment)
    return assessment
