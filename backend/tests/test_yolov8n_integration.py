"""Comprehensive tests for custom YOLOv8n integration, severity algorithm, multi-image, aggregation, and RPS."""

import io
import os
from unittest.mock import patch

import numpy as np
from PIL import Image
import pytest
from sqlalchemy import select

from app.gis.ai_damage_service import (
    CUSTOM_YOLO_CLASS_NAMES,
    DAMAGE_RISK_SCORES,
    DEFAULT_CLASS_CONFIDENCE_THRESHOLDS,
    AiDetectionBox,
    AiInferenceOutput,
    calculate_box_area_percentage,
    classify_severity_category,
    classify_visual_extent,
    compute_heuristic_severity,
    decode_yolov8_output,
    detect_road_damage,
    detect_road_damage_batch,
    invalidate_ai_runtime_cache,
    resolve_ai_model_path,
)
from app.gis.assessment_service import (
    aggregate_segment_ai_detections,
    compute_maintenance_rps,
    compute_segment_rhi_breakdown,
)
from app.gis.importer import NationalOsmImporter
from app.models.gis import AiDetectionResult, RoadSegment
from tests.conftest import FakeDirectory
from tests.test_gis_pipeline import write_synthetic_pbf


def _make_jpeg_bytes(w: int = 800, h: int = 800, color=(110, 110, 110)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color=color).save(buf, format="JPEG")
    return buf.getvalue()


def test_all_four_classes_and_extent_percentile_thresholds():
    assert CUSTOM_YOLO_CLASS_NAMES == {
        0: "pothole",
        1: "alligator_cracking",
        2: "lateral_cracking",
        3: "longitudinal_cracking",
    }
    assert DAMAGE_RISK_SCORES == {0: 70.0, 1: 65.0, 2: 50.0, 3: 45.0}

    # Pothole: p33=0.1772, p67=0.6209
    assert classify_visual_extent(0, 0.10) == "Small"
    assert classify_visual_extent(0, 0.30) == "Medium"
    assert classify_visual_extent(0, 0.90) == "Large"

    # Alligator cracking: p33=0.8157, p67=2.4138
    assert classify_visual_extent(1, 0.50) == "Small"
    assert classify_visual_extent(1, 1.50) == "Medium"
    assert classify_visual_extent(1, 3.00) == "Large"

    # Lateral cracking: p33=0.2446, p67=0.8261
    assert classify_visual_extent(2, 0.20) == "Small"
    assert classify_visual_extent(2, 0.50) == "Medium"
    assert classify_visual_extent(2, 1.10) == "Large"

    # Longitudinal cracking: p33=0.5572, p67=1.7281
    assert classify_visual_extent(3, 0.40) == "Small"
    assert classify_visual_extent(3, 1.00) == "Medium"
    assert classify_visual_extent(3, 2.50) == "Large"


def test_heuristic_severity_formula_and_categories():
    # Small longitudinal_cracking: 0.30*45 + 0.70*10 = 20.5 -> Low
    ext, score, cat = compute_heuristic_severity(3, 0.40)
    assert ext == "Small"
    assert score == 20.5
    assert cat == "Low"

    # Small pothole: 0.30*70 + 0.70*10 = 28.0 -> Medium
    ext, score, cat = compute_heuristic_severity(0, 0.10)
    assert ext == "Small"
    assert score == 28.0
    assert cat == "Medium"

    # Medium alligator_cracking: 0.30*65 + 0.70*50 = 54.5 -> High
    ext, score, cat = compute_heuristic_severity(1, 1.50)
    assert ext == "Medium"
    assert score == 54.5
    assert cat == "High"

    # Large longitudinal_cracking: 0.30*45 + 0.70*100 = 83.5 -> Immediate
    ext, score, cat = compute_heuristic_severity(3, 2.00)
    assert ext == "Large"
    assert score == 83.5
    assert cat == "Immediate"

    # Area percentage calculation
    pct = calculate_box_area_percentage(80, 100, 800, 800)
    assert pytest.approx(pct, rel=1e-4) == (8000 / 640000) * 100.0


def test_severity_category_boundaries():
    assert classify_severity_category(0.0) == "Low"
    assert classify_severity_category(24.99) == "Low"
    assert classify_severity_category(25.0) == "Medium"
    assert classify_severity_category(49.99) == "Medium"
    assert classify_severity_category(50.0) == "High"
    assert classify_severity_category(74.99) == "High"
    assert classify_severity_category(75.0) == "Immediate"
    assert classify_severity_category(100.0) == "Immediate"


def test_class_specific_confidence_thresholds_in_decode():
    # (1, 8, 2): 4 coords + 4 custom classes
    tensor = np.zeros((1, 8, 2), dtype=np.float32)
    # Candidate 0: alligator_cracking (cls 1) with conf 0.40 (< 0.475 threshold, should be filtered)
    tensor[0, 0, 0] = 200.0
    tensor[0, 1, 0] = 200.0
    tensor[0, 2, 0] = 100.0
    tensor[0, 3, 0] = 100.0
    tensor[0, 5, 0] = 0.40
    # Candidate 1: lateral_cracking (cls 2) with conf 0.31 (>= 0.285 threshold, should pass)
    tensor[0, 0, 1] = 500.0
    tensor[0, 1, 1] = 500.0
    tensor[0, 2, 1] = 80.0
    tensor[0, 3, 1] = 40.0
    tensor[0, 6, 1] = 0.31

    raw = decode_yolov8_output(
        tensor,
        orig_w=800,
        orig_h=800,
        scale=1.0,
        pad_left=0,
        pad_top=0,
        class_names=CUSTOM_YOLO_CLASS_NAMES,
        conf_threshold=0.20,
        iou_threshold=0.45,
    )
    filtered = [
        d for d in raw if d.confidence >= DEFAULT_CLASS_CONFIDENCE_THRESHOLDS[d.class_id]
    ]
    assert len(filtered) == 1
    assert filtered[0].damage_type == "lateral_cracking"
    assert filtered[0].class_id == 2


def test_invalid_image_and_batch_inference():
    out = detect_road_damage(b"not-an-image", enabled=True)
    assert out.status == "invalid_image"
    assert out.detections == []

    batch = detect_road_damage_batch([b"bad", _make_jpeg_bytes()], model_path="missing_xyz.pt")
    assert len(batch) == 2
    assert batch[0].status == "invalid_image"
    assert batch[1].status == "unavailable"


def test_road_segment_aggregation_and_rps_formula():
    d_pothole_immediate = AiDetectionResult(
        report_id="rep-1",
        damage_type="pothole",
        class_id=0,
        severity="Immediate",
        severity_score=91.0,
        confidence=0.88,
    )
    # Overlapping photo in same duplicate cluster of same defect -> deduplicated
    d_pothole_dup = AiDetectionResult(
        report_id="rep-1",
        damage_type="pothole",
        class_id=0,
        severity="High",
        severity_score=56.0,
        confidence=0.72,
    )
    d_crack_low = AiDetectionResult(
        report_id="rep-2",
        damage_type="longitudinal_cracking",
        class_id=3,
        severity="Low",
        severity_score=20.5,
        confidence=0.61,
    )

    agg = aggregate_segment_ai_detections(
        [d_pothole_immediate, d_pothole_dup, d_crack_low],
        {"rep-1": "grp-1", "rep-2": "grp-2"},
    )
    assert agg["raw_detection_count"] == 3
    assert agg["deduplicated_detection_count"] == 2
    assert agg["deduplication_applied"] is True
    assert agg["max_severity_score"] == 91.0  # never diluted by low-severity photo
    assert agg["avg_severity_score"] == round((91.0 + 20.5) / 2.0, 2)
    assert agg["category_counts"]["pothole"] == 1
    assert agg["category_counts"]["longitudinal_cracking"] == 1
    assert agg["severity_counts"] == {"Low": 1, "Medium": 0, "High": 0, "Immediate": 1}

    rps = compute_maintenance_rps(engineer_score_e=80.0, model_severity_m=91.0, public_report_score_u=50.0)
    expected = round(0.53 * 80.0 + 0.27 * 91.0 + 0.20 * 50.0, 2)
    assert rps["rps_score"] == expected
    assert rps["weights"] == {"E": 0.53, "M": 0.27, "U": 0.20}


def test_multi_image_report_persistence_and_segment_rps(app, client, database, tmp_path):
    pbf = str(tmp_path / "yolo_seed.osm.pbf")
    write_synthetic_pbf(pbf, include_removed_way=False)
    NationalOsmImporter(
        database=database,
        work_dir=str(tmp_path / "work"),
        directory_service=FakeDirectory(source="live"),
        max_segment_length_m=100.0,
    ).run_import(pbf, batch_key="yolo_seed", resume=False)
    app.extensions["srams"]["config"].gis_privacy_storage_dir = str(tmp_path / "uploads")

    side_effects = [
        AiInferenceOutput(
            status="completed",
            model_version="yolov8n-srams-v1",
            backend="ultralytics",
            inference_ms=15.0,
            image_width=800,
            image_height=800,
            detections=[
                AiDetectionBox(
                    damage_type="pothole",
                    damage_category="pothole",
                    raw_label="pothole",
                    severity="Immediate",
                    confidence=0.86,
                    bbox_norm=[0.2, 0.2, 0.5, 0.5],
                    bbox_px=[160, 160, 400, 400],
                    class_id=0,
                    area_percentage=9.0,
                    extent="Large",
                    severity_score=91.0,
                )
            ],
        ),
        AiInferenceOutput(
            status="completed",
            model_version="yolov8n-srams-v1",
            backend="ultralytics",
            inference_ms=14.0,
            image_width=800,
            image_height=800,
            detections=[
                AiDetectionBox(
                    damage_type="longitudinal_cracking",
                    damage_category="crack",
                    raw_label="longitudinal_cracking",
                    severity="Low",
                    confidence=0.65,
                    bbox_norm=[0.1, 0.1, 0.12, 0.2],
                    bbox_px=[80, 80, 96, 160],
                    class_id=3,
                    area_percentage=0.2,
                    extent="Small",
                    severity_score=20.5,
                )
            ],
        ),
    ]

    with patch("app.routes.gis_routes.detect_road_damage", side_effect=side_effects):
        resp = client.post(
            "/api/v1/reports",
            data={
                "latitude": "18.52005",
                "longitude": "73.84070",
                "location_accuracy_m": "5",
                "description": "Multi-photo road damage report",
                "images": [
                    (io.BytesIO(_make_jpeg_bytes()), "photo1.jpg"),
                    (io.BytesIO(_make_jpeg_bytes()), "photo2.jpg"),
                ],
            },
            content_type="multipart/form-data",
        )

    assert resp.status_code == 201
    body = resp.get_json()["data"]
    assert body["image_count"] == 2
    assert len(body["per_image_results"]) == 2
    assert len(body["ai_detections"]) == 2
    assert body["segment_id"] is not None

    with database.session() as session:
        rows = (
            session.execute(
                select(AiDetectionResult).where(AiDetectionResult.report_id == body["report_id"])
            )
            .scalars()
            .all()
        )
        assert len(rows) == 2
        assert all(r.segment_id == body["segment_id"] for r in rows)
        assert all(r.attachment_id is not None for r in rows)
        assert all(r.area_percentage is not None for r in rows)
        assert {r.extent for r in rows} == {"Large", "Small"}
        assert {r.severity for r in rows} == {"Immediate", "Low"}

        seg = session.get(RoadSegment, body["segment_id"])
        rhi = compute_segment_rhi_breakdown(session, seg)
        assert rhi["ai_aggregation"]["max_severity_score"] == 91.0
        assert rhi["rps_breakdown"]["model_severity_m"] == 91.0
        assert rhi["rps_breakdown"]["engineer_score_e"] == 0.0
        assert rhi["rps_breakdown"]["public_report_score_u"] == 25.0
        assert rhi["priority_score"] == round(0.27 * 91.0 + 0.20 * 25.0, 2)


def test_real_yolov8n_weights_inference():
    invalidate_ai_runtime_cache()
    weights = resolve_ai_model_path(None)
    assert weights is not None and weights.endswith("best.pt")
    assert os.path.isfile(weights)

    out = detect_road_damage(
        _make_jpeg_bytes(800, 800),
        model_path=weights,
        enabled=True,
        conf_threshold=0.20,
        iou_threshold=0.45,
        class_thresholds=DEFAULT_CLASS_CONFIDENCE_THRESHOLDS,
    )
    assert out.status in {"completed", "no_damage_detected"}
    assert out.backend == "ultralytics"
    assert out.model_version == "yolov8n-srams-v1"
    assert out.image_width == 800
    assert out.image_height == 800
