"""Automated tests for local OpenCV + Pillow image privacy redaction pipeline & fail-closed routes."""

import io
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image, ImageDraw

from app.gis.privacy_service import sanitize_and_redact_image
from tests.test_gis_api import _seed_gis


def _build_synthetic_street_with_plate_jpeg(width=640, height=420, include_exif=True) -> bytes:
    """Create a realistic synthetic street photo with a sharp white/yellow rectangular license plate."""
    img = Image.new("RGB", (width, height), color=(115, 118, 122))
    draw = ImageDraw.Draw(img)

    # Dark asphalt bands + road divider markings
    draw.rectangle([(0, 220), (width, height)], fill=(65, 68, 72))
    draw.rectangle([(305, 250), (335, 390)], fill=(235, 235, 235))

    # Vehicle rear bumper outline + rectangular license plate (white background + black text)
    px1, py1, px2, py2 = 220, 120, 410, 168
    draw.rectangle([(px1 - 25, py1 - 45), (px2 + 25, py2 + 25)], fill=(45, 55, 70))
    draw.rectangle([(px1, py1), (px2, py2)], fill=(248, 248, 245), outline=(15, 15, 15), width=3)

    # High-contrast block glyphs simulating plate characters ("MH12AB48")
    cx = px1 + 14
    for idx in range(8):
        draw.rectangle([(cx, py1 + 12), (cx + 12, py2 - 12)], fill=(12, 12, 12))
        if idx % 2 == 0:
            draw.rectangle([(cx + 3, py1 + 18), (cx + 9, py1 + 26)], fill=(248, 248, 245))
        cx += 20

    buf = io.BytesIO()
    if include_exif:
        exif = Image.Exif()
        exif[0x010F] = "TestCamCorp"  # Make
        exif[0x0110] = "FieldPhone-9"  # Model
        exif[0x0112] = 1  # Orientation normal
        img.save(buf, format="JPEG", quality=95, exif=exif.tobytes())
    else:
        img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def test_exif_pii_removed_and_orientation_normalized():
    # Create vertical stripe portrait oriented sideways (EXIF Orientation = 6 => 90 deg CW rotate needed)
    raw = Image.new("RGB", (80, 40), color=(30, 140, 210))
    exif = Image.Exif()
    exif[0x010F] = "SecretMaker"
    exif[0x0112] = 6  # Rotate 90 CW on display
    buf = io.BytesIO()
    raw.save(buf, format="JPEG", exif=exif.tobytes())

    out = sanitize_and_redact_image(buf.getvalue())
    assert out.status == "redacted"
    assert out.redaction_applied is True
    assert out.redacted_jpeg_bytes is not None

    with Image.open(io.BytesIO(out.redacted_jpeg_bytes)) as clean_img:
        assert len(clean_img.getexif()) == 0
        # Transposed dimensions swap (80x40 -> 40x80)
        assert clean_img.size == (40, 80)


def test_license_plate_detected_and_irreversibly_blurred():
    raw_bytes = _build_synthetic_street_with_plate_jpeg(include_exif=True)
    out = sanitize_and_redact_image(raw_bytes)
    assert out.status == "redacted"
    assert out.plates_detected >= 1
    assert out.redacted_jpeg_bytes is not None

    # Compare plate region sharpness before vs after redaction (blurred ROI loses sharp edge energy)
    orig_arr = np.array(Image.open(io.BytesIO(raw_bytes)).convert("L"), dtype=np.float32)
    red_arr = np.array(Image.open(io.BytesIO(out.redacted_jpeg_bytes)).convert("L"), dtype=np.float32)

    orig_roi = orig_arr[124:164, 224:406]
    red_roi = red_arr[124:164, 224:406]

    orig_grad = float(np.mean(np.abs(np.diff(orig_roi, axis=1))))
    red_grad = float(np.mean(np.abs(np.diff(red_roi, axis=1))))
    assert red_grad < orig_grad * 0.45

    with Image.open(io.BytesIO(out.redacted_jpeg_bytes)) as clean_img:
        assert len(clean_img.getexif()) == 0


def test_detected_face_box_irreversibly_blurred_and_counted():
    raw_bytes = _build_synthetic_street_with_plate_jpeg(include_exif=False)
    # Inject sharp high-frequency facial details at top-left simulating a detected pedestrian face ROI
    arr = np.array(Image.open(io.BytesIO(raw_bytes)).convert("RGB"))
    arr[30:90, 40:100] = (230, 195, 165)
    # Sharp checkerboard eyebrow/lash/iris/teeth details so interior gradient is high pre-blur
    for y in range(44, 58, 2):
        arr[y, 50:66] = (15, 15, 15)
        arr[y, 74:90] = (15, 15, 15)
    for x in range(54, 86, 3):
        arr[70:80, x : x + 2] = (25, 15, 15)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="JPEG", quality=95)

    with patch("app.gis.privacy_service._detect_faces", return_value=[(40, 30, 60, 60)]):
        out = sanitize_and_redact_image(buf.getvalue())

    assert out.status == "redacted"
    assert out.faces_detected == 1
    assert out.redacted_jpeg_bytes is not None
    red_arr = np.array(Image.open(io.BytesIO(out.redacted_jpeg_bytes)).convert("L"), dtype=np.float32)
    orig_gray = np.array(Image.open(io.BytesIO(buf.getvalue())).convert("L"), dtype=np.float32)
    orig_peak_grad = float(np.max(np.abs(np.diff(orig_gray[35:85, 45:95], axis=1))))
    red_peak_grad = float(np.max(np.abs(np.diff(red_arr[35:85, 45:95], axis=1))))
    assert red_peak_grad < orig_peak_grad * 0.35
    orig_mean_grad = float(np.mean(np.abs(np.diff(orig_gray[40:82, 48:92], axis=0))))
    red_mean_grad = float(np.mean(np.abs(np.diff(red_arr[40:82, 48:92], axis=0))))
    assert red_mean_grad < orig_mean_grad * 0.45


def test_fail_closed_when_detectors_unavailable_or_corrupt_image():
    # Corrupt payload fails closed
    corrupt = sanitize_and_redact_image(b"not-a-valid-image-stream")
    assert corrupt.status == "failed"
    assert corrupt.redacted_jpeg_bytes is None

    # Detector load failure transitions safely to pending_manual_review and exposes NO unredacted image
    valid_bytes = _build_synthetic_street_with_plate_jpeg(include_exif=False)
    with patch("app.gis.privacy_service._ensure_detectors", return_value=(False, "missing cascades")):
        degraded = sanitize_and_redact_image(valid_bytes)
    assert degraded.status == "pending_manual_review"
    assert degraded.redacted_jpeg_bytes is None
    assert degraded.redaction_applied is False


def test_citizen_report_and_inspection_evidence_privacy_end_to_end(client, app, database, tmp_path):
    _seed_gis(app, database, tmp_path)
    img_bytes = _build_synthetic_street_with_plate_jpeg(include_exif=True)

    rep = client.post(
        "/api/v1/reports",
        data={
            "latitude": "18.52005",
            "longitude": "73.84070",
            "location_accuracy_m": "6.0",
            "issue_type": "pothole",
            "description": "Large pothole next to parked cab",
            "image": (io.BytesIO(img_bytes), "street_plate.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert rep.status_code == 201
    data = rep.get_json()["data"]
    assert data["issue_type"] == "pothole"
    assert data["privacy_status"] == "redacted"
    assert data["plates_detected"] >= 1

    # Public preview route serves ONLY JPEG with stripped EXIF and nosniff header
    prev = client.get(f"/api/v1/reports/{data['report_id']}/preview")
    assert prev.status_code == 200
    assert prev.mimetype == "image/jpeg"
    assert prev.headers.get("X-Content-Type-Options") == "nosniff"
    with Image.open(io.BytesIO(prev.data)) as clean_img:
        assert len(clean_img.getexif()) == 0
