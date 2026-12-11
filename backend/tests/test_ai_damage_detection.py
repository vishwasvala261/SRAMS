"""Tests for YOLOv8 road damage detection pipeline and GIS report AI integration."""

import io
import json
from unittest.mock import patch

import numpy as np
from PIL import Image
from sqlalchemy import select

from app.gis.ai_damage_service import (
    AiDetectionBox,
    AiInferenceOutput,
    decode_yolov8_output,
    detect_road_damage,
    invalidate_ai_runtime_cache,
    letterbox_rgb,
    normalize_damage_label,
)
from app.gis.importer import NationalOsmImporter
from app.models.gis import AiDetectionResult
from tests.conftest import FakeDirectory
from tests.test_gis_pipeline import write_synthetic_pbf


def _seed_pune(app, database, tmp_path):
    pbf = str(tmp_path / "ai_seed.osm.pbf")
    write_synthetic_pbf(pbf, include_removed_way=False)
    NationalOsmImporter(
        database=database,
        work_dir=str(tmp_path / "work"),
        directory_service=FakeDirectory(source="live"),
        max_segment_length_m=100.0,
    ).run_import(pbf, batch_key="ai_seed", resume=False)
    app.extensions["srams"]["config"].gis_privacy_storage_dir = str(tmp_path / "uploads")


def test_normalize_damage_labels_and_letterbox():
    assert normalize_damage_label("D40") == ("pothole", "pothole", "High")
    assert normalize_damage_label("D00") == ("longitudinal_crack", "crack", "Low")
    assert normalize_damage_label("D10") == ("transverse_crack", "crack", "Medium")
    assert normalize_damage_label("D20") == ("alligator_crack", "crack", "Medium")
    assert normalize_damage_label("pothole") == ("pothole", "pothole", "High")

    img = np.zeros((480, 640, 3), dtype=np.uint8)
    blob, scale, pad_left, pad_top = letterbox_rgb(img, imgsz=640)
    assert blob.shape == (1, 3, 640, 640)
    assert blob.dtype == np.float32
    assert scale == 1.0
    assert pad_left == 0 and pad_top == 80


def test_decode_yolov8_output_maps_boxes_back_to_image_space():
    # (1, 8, 2): 4 coords + 4 classes (D00, D10, D20, D40)
    tensor = np.zeros((1, 8, 2), dtype=np.float32)
    # Candidate 0: high-confidence pothole at center (320, 320) size 160x120 in 640x640 letterboxed space
    # For original 640x480 image, scale=1.0, pad_top=80 -> y center in orig = 320-80 = 240
    tensor[0, 0, 0] = 320.0
    tensor[0, 1, 0] = 320.0
    tensor[0, 2, 0] = 160.0
    tensor[0, 3, 0] = 120.0
    tensor[0, 7, 0] = 0.89  # D40 pothole

    # Candidate 1: below threshold crack noise
    tensor[0, 0, 1] = 100.0
    tensor[0, 1, 1] = 100.0
    tensor[0, 2, 1] = 40.0
    tensor[0, 3, 1] = 40.0
    tensor[0, 4, 1] = 0.10

    boxes = decode_yolov8_output(
        tensor,
        orig_w=640,
        orig_h=480,
        scale=1.0,
        pad_left=0,
        pad_top=80,
        class_names={0: "D00", 1: "D10", 2: "D20", 3: "D40"},
        conf_threshold=0.25,
        iou_threshold=0.45,
    )
    assert len(boxes) == 1
    det = boxes[0]
    assert det.damage_type == "pothole"
    assert det.damage_category == "pothole"
    assert det.raw_label == "D40"
    assert det.severity == "Immediate"
    assert det.extent == "Large"
    assert det.severity_score == 91.0
    assert 0.88 <= det.confidence <= 0.90
    assert det.bbox_px == [240, 180, 400, 300]


def test_detect_road_damage_fails_gracefully_without_weights(tmp_path):
    invalidate_ai_runtime_cache()
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(100, 100, 100)).save(buf, format="JPEG")
    out = detect_road_damage(
        buf.getvalue(),
        model_path=str(tmp_path / "missing_model.onnx"),
        enabled=True,
    )
    assert out.status == "unavailable"
    assert out.detections == []
    # Never fabricate damage from invalid image
    bad = detect_road_damage(b"not-an-image", model_path=str(tmp_path / "missing.onnx"))
    assert bad.status == "invalid_image"


def test_citizen_report_persists_ai_detections_distinct_from_citizen_tag(client, app, database, tmp_path):
    _seed_pune(app, database, tmp_path)

    buf = io.BytesIO()
    Image.new("RGB", (128, 128), color=(90, 90, 90)).save(buf, format="JPEG")
    buf.seek(0)

    fake_ai = AiInferenceOutput(
        status="completed",
        model_version="yolov8s-rdd2022",
        backend="onnxruntime",
        inference_ms=18.5,
        image_width=128,
        image_height=128,
        detections=[
            AiDetectionBox(
                damage_type="pothole",
                damage_category="pothole",
                raw_label="D40",
                severity="severe",
                confidence=0.91,
                bbox_norm=[0.2, 0.3, 0.7, 0.8],
                bbox_px=[26, 38, 90, 102],
            )
        ],
    )

    with patch("app.routes.gis_routes.detect_road_damage", return_value=fake_ai):
        res = client.post(
            "/api/v1/reports",
            data={
                "latitude": "18.52005",
                "longitude": "73.84070",
                "location_accuracy_m": "4.0",
                "issue_type": "surface_crack",
                "description": "Deep crater near junction",
                "image": (buf, "road_damage.jpg"),
            },
            content_type="multipart/form-data",
        )
    assert res.status_code == 201
    payload = res.get_json()["data"]
    assert payload["ai_status"] == "completed"
    assert payload["ai_model_version"] == "yolov8s-rdd2022"
    assert payload["issue_type"] == "surface_crack"
    assert len(payload["ai_detections"]) == 1
    assert payload["ai_detections"][0]["damage_type"] == "pothole"
    assert payload["ai_detections"][0]["model_version"] == "yolov8s-rdd2022"
    assert payload["processing_status"] == "ai_processed"

    rep_id = payload["report_id"]
    seg_id = payload["segment_id"]
    assert seg_id

    # Verify citizen tag vs AI detection separation on single report & segment reports
    rep_detail = client.get(f"/api/v1/reports/{rep_id}").get_json()["data"]
    assert rep_detail["issue_type"] == "surface_crack"
    assert len(rep_detail["ai_detections"]) == 1
    assert rep_detail["ai_detections"][0]["damage_type"] == "pothole"

    seg_reports = client.get(f"/api/v1/road-segments/{seg_id}/reports").get_json()["data"]["items"]
    assert len(seg_reports) == 1
    assert seg_reports[0]["issue_type"] == "surface_crack"
    assert len(seg_reports[0]["ai_detections"]) == 1

    # Segment condition updates via AI estimate, while verified_by_engineer remains False!
    seg_detail = client.get(f"/api/v1/road-segments/{seg_id}").get_json()["data"]
    assert seg_detail["segment"]["properties"]["condition"] == "red"
    assert seg_detail["segment"]["properties"]["assessment_status"] == "ai_estimated"
    assert seg_detail["rhi"]["verified_by_engineer"] is False
    assert seg_detail["rhi"]["evidence_classification"] == "ai_detection_unverified"
    assert seg_detail["rhi"]["rhi_score"] is not None

    with database.session() as session:
        rows = session.execute(
            select(AiDetectionResult).where(AiDetectionResult.report_id == rep_id)
        ).scalars().all()
        versions = {r.model_version for r in rows}
        assert versions == {"citizen_issue_tag", "yolov8s-rdd2022"}


def test_real_yolov8_model_inference_on_rdd2022_sample(tmp_path):
    """Execute actual pre-trained RDD2022 YOLOv8s inference pipeline against a real road damage photo."""
    import importlib.util
    import os

    invalidate_ai_runtime_cache()
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    weights = os.path.join(backend_dir, "ai_models", "rdd2022_yolov8s.pt")
    sample_img = os.path.join(backend_dir, "ai_models", "rdd2022_showcase.jpg")
    if not (os.path.isfile(weights) and os.path.isfile(sample_img)):
        import pytest
        pytest.skip("RDD2022 YOLOv8s weights/sample not present on disk.")
    if importlib.util.find_spec("ultralytics") is None and not os.path.isfile(
        os.path.join(backend_dir, "ai_models", "rdd2022_yolov8s.onnx")
    ):
        import pytest
        pytest.skip("Neither ultralytics nor ONNX weights installed in active environment.")

    with open(sample_img, "rb") as fh:
        img_bytes = fh.read()
    out = detect_road_damage(
        img_bytes,
        model_path=weights,
        enabled=True,
        conf_threshold=0.25,
        iou_threshold=0.45,
    )
    assert out.status == "completed"
    assert out.backend in {"ultralytics", "onnxruntime", "opencv_dnn"}
    assert out.model_version == "yolov8s-rdd2022"
    assert len(out.detections) >= 1
    assert any(d.damage_category in {"crack", "pothole"} for d in out.detections)
    assert all(0.25 <= d.confidence <= 1.0 and len(d.bbox_norm) == 4 for d in out.detections)
