"""Tests for Multi-Factor Explainable Road Health Index (RHI v2) and RoadCorridor backfill."""

from datetime import datetime, timezone

import pytest

from app.gis.assessment_service import (
    compute_segment_rhi_breakdown,
    recalculate_segment_assessment,
)
from app.gis.constants import ASSESSMENT_AI_ESTIMATED, ASSESSMENT_VERIFIED
from app.gis.corridor_backfill import backfill_road_corridors, inspect_corridor_backfill_plan
from app.models.auth_roles import RoadMaintenanceAction
from app.models.gis import AiDetectionResult, CitizenReport, RoadSegment


def _seed_segment(session, *, seg_id="seg-rhi-1", highway="primary", surface=None):
    seg = RoadSegment(
        segment_id=seg_id,
        segment_key=f"key-{seg_id}",
        road_name="Karve Road",
        osm_way_ids="[1001]",
        primary_osm_way_id=1001,
        highway=highway,
        network_layer="motorable",
        surface=surface,
        geometry="LINESTRING(73.84 18.51, 73.841 18.51)",
        min_lon=73.84,
        min_lat=18.51,
        max_lon=73.841,
        max_lat=18.51,
        segment_length_m=95.0,
    )
    session.add(seg)
    session.flush()
    return seg


def test_rhi_v2_unverified_and_citizen_tag_only(database):
    with database.session() as session:
        seg = _seed_segment(session)
        a0 = recalculate_segment_assessment(session, seg)
        assert a0.assessment_status == "unverified"
        b0 = compute_segment_rhi_breakdown(session, seg)
        assert b0["rhi_score"] is None
        assert b0["verified_by_engineer"] is False

        # Add citizen issue tag ONLY (confidence=0.0): must stay insufficient_evidence, never verified!
        rep = CitizenReport(
            segment_id=seg.segment_id,
            latitude=18.51,
            longitude=73.8405,
            matching_status="matched",
        )
        session.add(rep)
        session.flush()
        session.add(
            AiDetectionResult(
                report_id=rep.report_id,
                damage_type="pothole",
                severity="reported",
                confidence=0.0,
                model_version="citizen_issue_tag",
            )
        )
        a1 = recalculate_segment_assessment(session, seg)
        assert a1.assessment_status == "insufficient_evidence"
        b1 = compute_segment_rhi_breakdown(session, seg)
        assert b1["evidence_classification"] == "citizen_complaint_only"
        assert b1["rhi_score"] is None


def test_rhi_v2_separates_ai_estimate_from_verified_engineer_and_maintenance_recovery(database):
    with database.session() as session:
        seg = _seed_segment(session, seg_id="seg-rhi-2", highway="primary", surface="asphalt")
        t1 = datetime(2026, 5, 1, 10, 0, 0, tzinfo=timezone.utc).replace(tzinfo=None)
        rep = CitizenReport(
            segment_id=seg.segment_id,
            latitude=18.51,
            longitude=73.8405,
            matching_status="matched",
            submitted_at=t1,
        )
        session.add(rep)
        session.flush()
        session.add(
            AiDetectionResult(
                report_id=rep.report_id,
                damage_type="pothole",
                severity="severe",
                confidence=0.92,
                model_version="yolov8s-rdd2022",
            )
        )
        a_ai = recalculate_segment_assessment(session, seg)
        assert a_ai.assessment_status == ASSESSMENT_AI_ESTIMATED
        assert a_ai.condition == "red"
        assert a_ai.priority_score == pytest.approx(27.95)
        assert a_ai.maintenance_priority == "low"

        b_ai = compute_segment_rhi_breakdown(session, seg)
        assert b_ai["verified_by_engineer"] is False
        assert b_ai["rps_breakdown"]["engineer_score_e"] == 0.0
        assert b_ai["rps_breakdown"]["model_severity_m"] == 85.0
        assert b_ai["rps_breakdown"]["public_report_score_u"] == 25.0
        assert 0.0 <= b_ai["rhi_score"] < 55.0
        assert {f["key"] for f in b_ai["factors"]} == {
            "defect_severity",
            "evidence_density",
            "surface_vulnerability",
            "road_importance",
            "maintenance_mitigation",
        }

        # Engineer verifies completed repair after report -> condition green, verified!
        t2 = datetime(2026, 5, 2, 12, 0, 0, tzinfo=timezone.utc).replace(tzinfo=None)
        act = RoadMaintenanceAction(
            segment_id=seg.segment_id,
            actor_role="civil_engineer",
            actor_id="ENG-001",
            previous_condition="red",
            new_condition="green",
            previous_priority="critical",
            new_priority="low",
            work_status="completed",
            inspection_notes="Hot-mix patching completed",
            created_at=t2,
        )
        session.add(act)
        session.flush()

        a_ver = recalculate_segment_assessment(session, seg)
        assert a_ver.assessment_status == ASSESSMENT_VERIFIED
        assert a_ver.condition == "green"
        b_ver = compute_segment_rhi_breakdown(session, seg)
        assert b_ver["verified_by_engineer"] is True
        assert b_ver["rhi_score"] > 80.0


def test_corridor_backfill_dry_run_and_apply(database):
    with database.session() as session:
        _seed_segment(session, seg_id="seg-bf-1", highway="secondary")
        session.commit()

    dry = backfill_road_corridors(database, dry_run=True)
    assert dry["schema_ready"] is True
    assert dry["segments_missing_road_id"] == 1
    assert dry["corridors_created"] == 0

    applied = backfill_road_corridors(database, dry_run=False)
    assert applied["corridors_created"] == 1
    assert applied["segments_linked"] == 1
    assert applied["segments_missing_road_id"] == 0

    # Idempotent second run creates 0 duplicate corridors
    again = inspect_corridor_backfill_plan(database)
    assert again["existing_corridors"] == 1
    assert again["segments_missing_road_id"] == 0
