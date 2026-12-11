"""
Citizen report matching, duplicate report grouping, image privacy redaction,
road physical condition aggregation, and maintenance priority computation.
"""

from datetime import date, datetime, timezone
import hashlib
import json
import math
import os
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from shapely import wkt as shapely_wkt
from sqlalchemy import inspect as sa_inspect, select
from sqlalchemy.orm import Session

from ..models.auth_roles import RoadMaintenanceAction
from ..models.gis import (
    AiDetectionResult,
    CitizenReport,
    ImagePrivacyRecord,
    RoadAssessment,
    RoadSegment,
    road_segment_load_options,
)
from ..models.gis_types import bbox_filter_clause
from .constants import (
    ASSESSMENT_AI_ESTIMATED,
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
    RHI_WEIGHTS,
    ROAD_IMPORTANCE_WEIGHTS,
)
from .geometry_utils import haversine_distance_m, local_bearing_deg, point_to_line_distance_m

SEVERITY_SCORES = {
    "low": 1.0,
    "moderate": 2.0,
    "medium": 2.0,
    "high": 3.0,
    "severe": 3.5,
    "critical": 4.0,
    "immediate": 4.0,
}

_FALLBACK_SEVERITY_100 = {
    "low": 20.0,
    "moderate": 40.0,
    "medium": 40.0,
    "high": 65.0,
    "severe": 85.0,
    "critical": 90.0,
    "immediate": 91.0,
}

RPS_WEIGHTS = {
    "E": 0.53,  # Independent engineer assessment (0-100)
    "M": 0.27,  # AI model severity assessment (0-100)
    "U": 0.20,  # Public / user report score (0-100)
}

_SURFACE_VULNERABILITY = {
    "concrete": 0.10,
    "pcc": 0.10,
    "asphalt": 0.15,
    "bitumen": 0.15,
    "paved": 0.20,
    "paving_stones": 0.35,
    "sett": 0.40,
    "cobblestone": 0.45,
    "compacted": 0.60,
    "fine_gravel": 0.65,
    "gravel": 0.70,
    "unpaved": 0.80,
    "dirt": 0.85,
    "earth": 0.85,
    "mud": 0.90,
    "sand": 0.90,
}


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
    candidate_filter: Optional[Callable[[RoadSegment], bool]] = None,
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
    stmt = (
        select(RoadSegment)
        .options(*road_segment_load_options(session))
        .where(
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
    )
    candidates = session.execute(stmt).scalars().all()
    if not candidates:
        return {"status": "unmatched_no_road", "segment_id": None, "distance_m": None}
    if candidate_filter is not None:
        candidates = [seg for seg in candidates if candidate_filter(seg)]
        if not candidates:
            return {"status": "unmatched_out_of_scope", "segment_id": None, "distance_m": None}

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


def _surface_vulnerability_score(surface: Optional[str]) -> Tuple[float, str]:
    clean = str(surface or "").strip().lower()
    if not clean:
        return 0.35, "missing_neutral"
    for key, val in _SURFACE_VULNERABILITY.items():
        if key in clean:
            return val, "measured"
    return 0.35, "estimated_unknown_surface"


def _rhi_grade(score: Optional[float]) -> str:
    if score is None:
        return "unassessed"
    if score >= 85.0:
        return "A"
    if score >= 70.0:
        return "B"
    if score >= 50.0:
        return "C"
    if score >= 30.0:
        return "D"
    return "F"


def _detection_severity_100(det: AiDetectionResult) -> float:
    score = getattr(det, "severity_score", None)
    if score is not None and math.isfinite(float(score)):
        return max(0.0, min(100.0, float(score)))
    return _FALLBACK_SEVERITY_100.get(str(det.severity or "").strip().lower(), 25.0)


def _normalize_severity_band(det: AiDetectionResult, score_100: float) -> str:
    raw = str(det.severity or "").strip().lower()
    if raw == "immediate":
        return "Immediate"
    if raw == "low":
        return "Low"
    if raw in {"medium", "moderate"}:
        return "Medium"
    if raw in {"high", "severe", "critical"}:
        return "High"
    if score_100 < 25.0:
        return "Low"
    if score_100 < 50.0:
        return "Medium"
    if score_100 < 75.0:
        return "High"
    return "Immediate"


def aggregate_segment_ai_detections(
    detections: List[AiDetectionResult],
    report_to_group: Dict[str, str],
) -> Dict[str, Any]:
    """
    Aggregate AI detections at the road-segment level.

    Deduplicates overlapping detections of the same damage category within the same
    report/duplicate cluster (retaining the highest-severity instance) so multiple
    overlapping photos of one defect are not double-counted, and preserves maximum
    severity so a serious pothole is never diluted by low-severity photographs.
    """
    deduped: Dict[Tuple[str, str], AiDetectionResult] = {}
    for det in detections:
        grp = report_to_group.get(det.report_id, det.report_id)
        dtype = str(det.damage_type or "unknown").strip().lower()
        key = (grp, dtype)
        prev = deduped.get(key)
        if prev is None:
            deduped[key] = det
        else:
            prev_key = (_detection_severity_100(prev), float(prev.confidence or 0.0))
            curr_key = (_detection_severity_100(det), float(det.confidence or 0.0))
            if curr_key > prev_key:
                deduped[key] = det

    deduped_list = list(deduped.values())
    category_counts: Dict[str, int] = {
        "pothole": 0,
        "alligator_cracking": 0,
        "lateral_cracking": 0,
        "longitudinal_cracking": 0,
    }
    severity_counts: Dict[str, int] = {
        "Low": 0,
        "Medium": 0,
        "High": 0,
        "Immediate": 0,
    }
    scores: List[float] = []

    for det in deduped_list:
        dtype = str(det.damage_type or "other").strip().lower()
        category_counts[dtype] = category_counts.get(dtype, 0) + 1
        s100 = _detection_severity_100(det)
        scores.append(s100)
        band = _normalize_severity_band(det, s100)
        severity_counts[band] = severity_counts.get(band, 0) + 1

    max_sev = round(max(scores), 2) if scores else 0.0
    avg_sev = round(sum(scores) / len(scores), 2) if scores else 0.0

    return {
        "max_severity_score": max_sev,
        "avg_severity_score": avg_sev,
        "category_counts": category_counts,
        "severity_counts": severity_counts,
        "raw_detection_count": len(detections),
        "deduplicated_detection_count": len(deduped_list),
        "deduplication_applied": len(deduped_list) < len(detections),
    }


def compute_maintenance_rps(
    engineer_score_e: float,
    model_severity_m: float,
    public_report_score_u: float,
) -> Dict[str, Any]:
    """
    Compute SRAMS Maintenance Priority Score:
        RPS = 0.53 * E + 0.27 * M + 0.20 * U
    keeping engineer assessment (E), AI model severity (M), and public report score (U)
    strictly separated without double-counting.
    """
    e_val = max(0.0, min(100.0, float(engineer_score_e)))
    m_val = max(0.0, min(100.0, float(model_severity_m)))
    u_val = max(0.0, min(100.0, float(public_report_score_u)))
    rps = round(
        max(0.0, min(100.0, (RPS_WEIGHTS["E"] * e_val) + (RPS_WEIGHTS["M"] * m_val) + (RPS_WEIGHTS["U"] * u_val))),
        2,
    )

    return {
        "rps_score": rps,
        "engineer_score_e": round(e_val, 2),
        "model_severity_m": round(m_val, 2),
        "public_report_score_u": round(u_val, 2),
        "weights": dict(RPS_WEIGHTS),
    }


def _fetch_maintenance_actions(session: Session, segment_id: str) -> List[RoadMaintenanceAction]:
    try:
        insp = sa_inspect(session.get_bind())
        if not insp.has_table("road_maintenance_actions"):
            return []
        return (
            session.execute(
                select(RoadMaintenanceAction)
                .where(RoadMaintenanceAction.segment_id == segment_id)
                .order_by(RoadMaintenanceAction.created_at.desc())
                .limit(50)
            )
            .scalars()
            .all()
        )
    except Exception:
        return []


def compute_segment_rhi_breakdown(
    session: Session,
    segment: RoadSegment,
    *,
    reports: Optional[List[CitizenReport]] = None,
    detections: Optional[List[AiDetectionResult]] = None,
    maintenance_actions: Optional[List[RoadMaintenanceAction]] = None,
) -> Dict[str, Any]:
    """
    Compute explainable, reproducible multi-factor Road Health Index (RHI v2, `0..100` where
    `100` is healthy) separately from urgency (`priority_score`, `0..100` where higher is urgent).
    Separates verified engineer inspections, AI damage detections, and citizen complaints.
    """
    if reports is None:
        reports = (
            session.execute(
                select(CitizenReport).where(CitizenReport.segment_id == segment.segment_id)
            )
            .scalars()
            .all()
        )
    if detections is None:
        if reports:
            rep_ids = [r.report_id for r in reports]
            detections = (
                session.execute(
                    select(AiDetectionResult).where(AiDetectionResult.report_id.in_(rep_ids))
                )
                .scalars()
                .all()
            )
        else:
            detections = []
    if maintenance_actions is None:
        maintenance_actions = _fetch_maintenance_actions(session, segment.segment_id)

    verified_actions = [
        a for a in maintenance_actions if str(a.actor_role or "").lower() == "civil_engineer"
    ]
    latest_action = maintenance_actions[0] if maintenance_actions else None
    latest_completed = next(
        (a for a in maintenance_actions if str(a.work_status or "").lower() == "completed"),
        None,
    )
    open_actions = [
        a
        for a in maintenance_actions
        if str(a.work_status or "").lower() in {"reported", "scheduled", "in_progress"}
    ]

    ai_only_detections = [
        d
        for d in detections
        if str(d.model_version or "") != "citizen_issue_tag" and float(d.confidence or 0.0) >= 0.25
    ]
    citizen_tags = [
        d for d in detections if str(d.model_version or "") == "citizen_issue_tag"
    ]

    # Deduplicate AI detections per report duplicate cluster
    report_to_group = {r.report_id: (r.duplicate_group_id or r.report_id) for r in reports}
    report_submitted_at = {r.report_id: r.submitted_at for r in reports}
    unique_ai_groups: Dict[str, List[AiDetectionResult]] = {}
    post_repair_ai_groups: Dict[str, List[AiDetectionResult]] = {}
    completed_cutoff = latest_completed.created_at if latest_completed is not None else None

    for det in ai_only_detections:
        grp = report_to_group.get(det.report_id, det.report_id)
        unique_ai_groups.setdefault(grp, []).append(det)
        sub_at = report_submitted_at.get(det.report_id)
        if completed_cutoff is None or (sub_at is not None and sub_at > completed_cutoff):
            post_repair_ai_groups.setdefault(grp, []).append(det)

    # Determine evidence source authority without conflating AI and engineer inspections
    latest_verified = verified_actions[0] if verified_actions else None
    has_engineer_verification = latest_verified is not None or (
        str(segment.assessment_status or "").lower() == ASSESSMENT_VERIFIED
        and segment.condition in {CONDITION_GREEN, CONDITION_YELLOW, CONDITION_RED}
    )

    importance_val = float(ROAD_IMPORTANCE_WEIGHTS.get(segment.highway or "", 0.35))
    surface_vuln, surface_status = _surface_vulnerability_score(segment.surface)

    today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    has_overdue_maintenance = any(
        (a.scheduled_date and str(a.scheduled_date) < today_iso) for a in open_actions
    )
    active_groups_map = (
        post_repair_ai_groups if latest_completed is not None else unique_ai_groups
    )

    max_sev_score = 0.0
    max_det_conf = 0.0
    total_weighted = 0.0
    for grp_dets in active_groups_map.values():
        best_det = max(
            grp_dets,
            key=lambda d: SEVERITY_SCORES.get(str(d.severity or "").lower(), 1.0)
            * float(d.confidence or 0.0),
        )
        conf_val = min(1.0, max(0.0, float(best_det.confidence or 0.0)))
        sev_val = SEVERITY_SCORES.get(str(best_det.severity or "").lower(), 1.0)
        max_sev_score = max(max_sev_score, sev_val)
        max_det_conf = max(max_det_conf, conf_val)
        total_weighted += sev_val * conf_val

    valid_groups = len(active_groups_map)

    active_ai_detections = [det for grp_dets in active_groups_map.values() for det in grp_dets]
    ai_aggregation = aggregate_segment_ai_detections(active_ai_detections, report_to_group)

    unique_report_clusters = len({report_to_group.get(r.report_id, r.report_id) for r in reports})
    public_report_score_u = min(100.0, float(unique_report_clusters) * 25.0) if reports else 0.0
    model_severity_m = float(ai_aggregation["max_severity_score"])

    if not has_engineer_verification and valid_groups == 0:
        evidence_cls = "citizen_complaint_only" if (reports or citizen_tags) else "unverified"
        status_out = ASSESSMENT_INSUFFICIENT if (reports or citizen_tags) else ASSESSMENT_UNVERIFIED
        rps_breakdown = compute_maintenance_rps(0.0, 0.0, public_report_score_u)
        return {
            "algorithm_version": ASSESSMENT_ALGORITHM_VERSION,
            "rhi_score": None,
            "rhi_grade": "unassessed",
            "condition": CONDITION_GREY,
            "assessment_status": status_out,
            "priority_score": None,
            "maintenance_priority": PRIORITY_UNASSESSED,
            "evidence_classification": evidence_cls,
            "verified_by_engineer": False,
            "ai_detection_count": len(ai_only_detections),
            "citizen_report_count": len(reports),
            "citizen_tag_count": len(citizen_tags),
            "unique_damage_groups": 0,
            "maintenance_actions_count": len(maintenance_actions),
            "ai_aggregation": ai_aggregation,
            "rps_breakdown": rps_breakdown,
            "weights": dict(RHI_WEIGHTS),
            "factors": [
                {
                    "key": "evidence_sufficiency",
                    "label": "Inspection & AI Damage Evidence",
                    "raw_value": len(reports),
                    "weight": RHI_WEIGHTS["defect_severity"],
                    "impact": 0.0,
                    "data_status": "missing" if not reports else "unverified_citizen_only",
                },
                {
                    "key": "surface_vulnerability",
                    "label": "Road Surface Resilience",
                    "raw_value": segment.surface or "unknown",
                    "weight": RHI_WEIGHTS["surface_vulnerability"],
                    "impact": 0.0,
                    "data_status": surface_status,
                },
            ],
        }

    # Combine verified engineer assessment and/or AI damage telemetry
    avg_weighted = (total_weighted / valid_groups) if valid_groups > 0 else 0.0
    max_damage_ratio = min(1.0, (max_sev_score / 3.5) * max(0.5, max_det_conf)) if valid_groups else 0.0
    avg_damage_ratio = min(1.0, avg_weighted / 2.8) if valid_groups else 0.0
    ai_damage_ratio = (0.65 * max_damage_ratio) + (0.35 * avg_damage_ratio)

    verified_cond = (
        str(latest_verified.new_condition).lower()
        if latest_verified is not None and latest_verified.new_condition
        else (str(segment.condition).lower() if has_engineer_verification else None)
    )
    verified_cond_ratio = {"red": 0.90, "yellow": 0.45, "green": 0.05}.get(verified_cond or "", None)

    if verified_cond_ratio is not None and valid_groups > 0:
        # Both verified engineer inspection and post-inspection/active AI signals exist
        combined_damage_ratio = max(verified_cond_ratio * 0.70 + ai_damage_ratio * 0.30, ai_damage_ratio if verified_cond == "green" and post_repair_ai_groups else verified_cond_ratio)
        evidence_cls = "verified_plus_ai_telemetry"
    elif verified_cond_ratio is not None:
        combined_damage_ratio = verified_cond_ratio
        evidence_cls = "verified_engineer_inspection"
    else:
        combined_damage_ratio = ai_damage_ratio
        evidence_cls = "ai_detection_unverified"

    defect_penalty = round(combined_damage_ratio * (RHI_WEIGHTS["defect_severity"] * 100.0), 2)
    density_penalty = round((min(valid_groups, 5) / 5.0) * (RHI_WEIGHTS["evidence_density"] * 100.0), 2)
    surface_penalty = round(surface_vuln * (RHI_WEIGHTS["surface_vulnerability"] * 100.0), 2)

    maintenance_delta = 0.0
    if latest_completed is not None and not post_repair_ai_groups and verified_cond == CONDITION_GREEN:
        maintenance_delta = -6.0  # verified repair completed with no new distress
    elif has_overdue_maintenance:
        maintenance_delta = RHI_WEIGHTS["maintenance_mitigation"] * 100.0
    elif open_actions:
        maintenance_delta = round(RHI_WEIGHTS["maintenance_mitigation"] * 50.0, 2)

    raw_rhi = 100.0 - defect_penalty - density_penalty - surface_penalty - maintenance_delta
    rhi_score = round(max(0.0, min(100.0, raw_rhi)), 2)

    # Determine Condition (red|yellow|green)
    if verified_cond in {CONDITION_RED, CONDITION_YELLOW, CONDITION_GREEN} and not post_repair_ai_groups:
        condition = verified_cond
    elif max_sev_score >= 3.0 or rhi_score < 50.0:
        condition = CONDITION_RED
    elif max_sev_score >= 1.8 or rhi_score < 78.0:
        condition = CONDITION_YELLOW
    else:
        condition = CONDITION_GREEN

    assessment_status = ASSESSMENT_VERIFIED if has_engineer_verification else ASSESSMENT_AI_ESTIMATED

    # Separate Maintenance Priority Score: RPS = 0.53*E + 0.27*M + 0.20*U
    # E (engineer), M (model severity), and U (public report score) remain strictly independent.
    engineer_score_e = {"red": 90.0, "yellow": 50.0, "green": 10.0}.get(verified_cond or "", 0.0)
    rps_breakdown = compute_maintenance_rps(
        engineer_score_e=engineer_score_e,
        model_severity_m=model_severity_m,
        public_report_score_u=public_report_score_u,
    )
    priority_score = rps_breakdown["rps_score"]

    if priority_score >= 75.0:
        priority = PRIORITY_CRITICAL
    elif priority_score >= 55.0:
        priority = PRIORITY_HIGH
    elif priority_score >= 30.0:
        priority = PRIORITY_MEDIUM
    else:
        priority = PRIORITY_LOW

    importance_component = importance_val * 22.0

    return {
        "algorithm_version": ASSESSMENT_ALGORITHM_VERSION,
        "rhi_score": rhi_score,
        "rhi_grade": _rhi_grade(rhi_score),
        "condition": condition,
        "assessment_status": assessment_status,
        "priority_score": priority_score,
        "maintenance_priority": priority,
        "evidence_classification": evidence_cls,
        "verified_by_engineer": has_engineer_verification,
        "ai_detection_count": len(ai_only_detections),
        "citizen_report_count": len(reports),
        "citizen_tag_count": len(citizen_tags),
        "unique_damage_groups": valid_groups,
        "maintenance_actions_count": len(maintenance_actions),
        "ai_aggregation": ai_aggregation,
        "rps_breakdown": rps_breakdown,
        "weights": dict(RHI_WEIGHTS),
        "factors": [
            {
                "key": "defect_severity",
                "label": "Verified & AI Defect Severity",
                "raw_value": round(combined_damage_ratio, 3),
                "weight": RHI_WEIGHTS["defect_severity"],
                "impact": round(-defect_penalty, 2),
                "data_status": "verified" if has_engineer_verification else "ai_inferred",
            },
            {
                "key": "evidence_density",
                "label": "Unique Damage Cluster Density",
                "raw_value": valid_groups,
                "weight": RHI_WEIGHTS["evidence_density"],
                "impact": round(-density_penalty, 2),
                "data_status": "measured",
            },
            {
                "key": "surface_vulnerability",
                "label": "Surface Material Vulnerability",
                "raw_value": segment.surface or "unknown (neutral assumption)",
                "weight": RHI_WEIGHTS["surface_vulnerability"],
                "impact": round(-surface_penalty, 2),
                "data_status": surface_status,
            },
            {
                "key": "road_importance",
                "label": "Road Classification Weight (Priority)",
                "raw_value": f"{segment.highway} ({importance_val:.2f})",
                "weight": RHI_WEIGHTS["road_importance"],
                "impact": round(importance_component, 2),
                "data_status": "measured",
            },
            {
                "key": "maintenance_mitigation",
                "label": "Maintenance Backlog / Recovery",
                "raw_value": (
                    "completed_repair"
                    if maintenance_delta < 0
                    else ("overdue_work" if has_overdue_maintenance else ("open_work" if open_actions else "none"))
                ),
                "weight": RHI_WEIGHTS["maintenance_mitigation"],
                "impact": round(-maintenance_delta, 2),
                "data_status": "measured" if maintenance_actions else "none_recorded",
            },
        ],
    }


def recalculate_segment_assessment(session: Session, segment: RoadSegment) -> RoadAssessment:
    """
    Aggregate verified inspections, maintenance history, deduplicated AI detection evidence,
    and road metadata into segment physical condition, Road Health Index (RHI v2), and maintenance priority.
    """
    reports = (
        session.execute(
            select(CitizenReport).where(CitizenReport.segment_id == segment.segment_id)
        )
        .scalars()
        .all()
    )
    segment.report_count = len(reports)

    breakdown = compute_segment_rhi_breakdown(session, segment, reports=reports)
    condition = str(breakdown["condition"])
    status = str(breakdown["assessment_status"])
    priority = str(breakdown["maintenance_priority"])
    priority_score = breakdown["priority_score"]
    valid_groups = int(breakdown["unique_damage_groups"])

    now = _utc_now()
    segment.condition = condition
    segment.assessment_status = status
    if status in {ASSESSMENT_VERIFIED, ASSESSMENT_AI_ESTIMATED}:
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
