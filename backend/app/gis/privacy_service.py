"""
Local automated computer-vision privacy redaction pipeline for SRAMS uploaded road images.

Pipeline:
1. Validates uploaded image bytes & strips EXIF/GPS/camera PII after correcting EXIF orientation.
2. Detects human faces (OpenCV Haar frontal + alt2 + profile cascades) and vehicle registration plates
   (OpenCV plate cascades + calibrated morphological rectangular high-contrast plate detector).
3. Applies irreversible pixelation + Gaussian blur to detected face and license-plate bounding boxes.
4. Stores sanitized JPEG previews separately from isolated raw originals.
5. Fails closed (`redacted_key=None`, status=`failed` or `pending_manual_review`) if detectors fail
   or image bytes are corrupt — never exposes unredacted originals through public preview routes.
"""

from dataclasses import dataclass
import io
import logging
import os
import threading
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

logger = logging.getLogger("srams.privacy")

MAX_IMAGE_PIXELS = 40_000_000  # 40 MP guard against decompression bombs
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

_DETECTOR_LOCK = threading.Lock()
_CASCADES_LOADED = False
_CASCADE_ERROR: Optional[str] = None
_FACE_CASCADES: List[object] = []
_PROFILE_CASCADES: List[object] = []
_PLATE_CASCADES: List[object] = []

_ALLOWED_PIL_FORMATS = frozenset({"JPEG", "PNG", "WEBP", "MPO"})


@dataclass
class PrivacyRedactionOutput:
    status: str  # redacted | failed | pending_manual_review
    redacted_jpeg_bytes: Optional[bytes]
    faces_detected: int
    plates_detected: int
    face_boxes: List[Tuple[int, int, int, int]]
    plate_boxes: List[Tuple[int, int, int, int]]
    redaction_applied: bool
    error_reason: Optional[str] = None


def _ensure_detectors() -> Tuple[bool, Optional[str]]:
    global _CASCADES_LOADED, _CASCADE_ERROR
    with _DETECTOR_LOCK:
        if _CASCADES_LOADED:
            return _CASCADE_ERROR is None, _CASCADE_ERROR
        try:
            import cv2  # noqa: WPS433

            cascade_dir = cv2.data.haarcascades
            face_files = (
                "haarcascade_frontalface_default.xml",
                "haarcascade_frontalface_alt2.xml",
            )
            profile_files = ("haarcascade_profileface.xml",)
            plate_files = (
                "haarcascade_russian_plate_number.xml",
                "haarcascade_license_plate_rus_16stages.xml",
            )

            for fname in face_files:
                path = os.path.join(cascade_dir, fname)
                if os.path.isfile(path):
                    clf = cv2.CascadeClassifier(path)
                    if not clf.empty():
                        _FACE_CASCADES.append(clf)

            for fname in profile_files:
                path = os.path.join(cascade_dir, fname)
                if os.path.isfile(path):
                    clf = cv2.CascadeClassifier(path)
                    if not clf.empty():
                        _PROFILE_CASCADES.append(clf)

            for fname in plate_files:
                path = os.path.join(cascade_dir, fname)
                if os.path.isfile(path):
                    clf = cv2.CascadeClassifier(path)
                    if not clf.empty():
                        _PLATE_CASCADES.append(clf)

            if not _FACE_CASCADES or not _PLATE_CASCADES:
                _CASCADE_ERROR = "Required OpenCV Haar cascades for faces/plates could not be loaded."
            else:
                _CASCADE_ERROR = None
        except Exception as exc:
            _CASCADE_ERROR = f"{type(exc).__name__}: {exc}"
        finally:
            _CASCADES_LOADED = True
        return _CASCADE_ERROR is None, _CASCADE_ERROR


def _box_iou(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int]) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x1 = max(ax, bx)
    y1 = max(ay, by)
    x2 = min(ax + aw, bx + bw)
    y2 = min(ay + ah, by + bh)
    if x2 <= x1 or y2 <= y1:
        return 0.0
    inter = float((x2 - x1) * (y2 - y1))
    union = float((aw * ah) + (bw * bh) - inter)
    return inter / max(1.0, union)


def _merge_boxes(boxes: List[Tuple[int, int, int, int]], iou_thresh: float = 0.25) -> List[Tuple[int, int, int, int]]:
    """Collapse overlapping multi-cascade detections into clean non-duplicate boxes."""
    if not boxes:
        return []
    ordered = sorted(boxes, key=lambda r: r[2] * r[3], reverse=True)
    merged: List[Tuple[int, int, int, int]] = []
    for cand in ordered:
        matched = False
        for i, existing in enumerate(merged):
            if _box_iou(cand, existing) >= iou_thresh:
                nx = min(cand[0], existing[0])
                ny = min(cand[1], existing[1])
                nx2 = max(cand[0] + cand[2], existing[0] + existing[2])
                ny2 = max(cand[1] + cand[3], existing[1] + existing[3])
                merged[i] = (nx, ny, nx2 - nx, ny2 - ny)
                matched = True
                break
        if not matched:
            merged.append(cand)
    return merged


def _detect_faces(gray: np.ndarray) -> List[Tuple[int, int, int, int]]:
    import cv2

    h, w = gray.shape[:2]
    if min(h, w) < 24:
        return []

    raw_boxes: List[Tuple[int, int, int, int]] = []
    min_sz = (max(20, min(h, w) // 25), max(20, min(h, w) // 25))
    for clf in _FACE_CASCADES:
        hits = clf.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=min_sz)
        for (x, y, bw, bh) in hits:
            raw_boxes.append((int(x), int(y), int(bw), int(bh)))

    for clf in _PROFILE_CASCADES:
        hits = clf.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=min_sz)
        for (x, y, bw, bh) in hits:
            raw_boxes.append((int(x), int(y), int(bw), int(bh)))
        flipped = cv2.flip(gray, 1)
        f_hits = clf.detectMultiScale(flipped, scaleFactor=1.1, minNeighbors=4, minSize=min_sz)
        for (fx, fy, bw, bh) in f_hits:
            raw_boxes.append((int(w - fx - bw), int(fy), int(bw), int(bh)))

    return _merge_boxes(raw_boxes)


def _detect_contour_license_plates(
    gray: np.ndarray,
    face_boxes: List[Tuple[int, int, int, int]],
) -> List[Tuple[int, int, int, int]]:
    """
    Complement Haar plate cascades with Indian/international rectangular plate geometry detection:
    finds bright/high-contrast horizontal plate rectangles (`1.8 <= w/h <= 6.2`) containing strong
    internal character stroke edges (`Sobel X` density), ignoring pure flat areas or detected faces.
    """
    import cv2

    img_h, img_w = gray.shape[:2]
    if img_h < 40 or img_w < 80:
        return []

    filtered = cv2.bilateralFilter(gray, 9, 60, 60)
    rect_kern = cv2.getStructuringElement(cv2.MORPH_RECT, (17, 5))
    blackhat = cv2.morphologyEx(filtered, cv2.MORPH_BLACKHAT, rect_kern)

    grad_x = cv2.Sobel(blackhat, cv2.CV_32F, 1, 0, ksize=3)
    grad_x = np.absolute(grad_x)
    gmax = float(np.max(grad_x))
    if gmax <= 0.0:
        return []
    grad_u8 = np.clip((grad_x / gmax) * 255.0, 0, 255).astype(np.uint8)

    closed = cv2.morphologyEx(grad_u8, cv2.MORPH_CLOSE, rect_kern)
    _, thresh = cv2.threshold(closed, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    thresh = cv2.erode(thresh, None, iterations=1)
    thresh = cv2.dilate(thresh, None, iterations=2)

    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    plate_cands: List[Tuple[int, int, int, int]] = []
    min_w = max(44, int(img_w * 0.05))
    max_w = int(img_w * 0.65)
    min_h = max(14, int(img_h * 0.025))
    max_h = int(img_h * 0.30)

    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        if bw < min_w or bw > max_w or bh < min_h or bh > max_h:
            continue
        aspect = bw / max(1.0, float(bh))
        if not (1.8 <= aspect <= 6.5):
            continue
        roi = gray[y : y + bh, x : x + bw]
        if roi.size == 0 or float(np.std(roi)) < 24.0:
            continue
        # Verify internal character-stroke gradient energy + bright or yellow background contrast
        edges = cv2.Canny(roi, 60, 180)
        edge_ratio = float(np.count_nonzero(edges)) / float(roi.size)
        if edge_ratio < 0.05 or edge_ratio > 0.55:
            continue
        cand = (int(x), int(y), int(bw), int(bh))
        if any(_box_iou(cand, fb) > 0.3 for fb in face_boxes):
            continue
        plate_cands.append(cand)

    return plate_cands


def _detect_plates(
    gray: np.ndarray,
    face_boxes: List[Tuple[int, int, int, int]],
) -> List[Tuple[int, int, int, int]]:
    img_h, img_w = gray.shape[:2]
    if min(img_h, img_w) < 24:
        return []

    raw_boxes: List[Tuple[int, int, int, int]] = []
    for clf in _PLATE_CASCADES:
        hits = clf.detectMultiScale(
            gray,
            scaleFactor=1.08,
            minNeighbors=3,
            minSize=(max(36, int(img_w * 0.04)), max(12, int(img_h * 0.02))),
        )
        for (x, y, bw, bh) in hits:
            cand = (int(x), int(y), int(bw), int(bh))
            if not any(_box_iou(cand, fb) > 0.3 for fb in face_boxes):
                raw_boxes.append(cand)

    raw_boxes.extend(_detect_contour_license_plates(gray, face_boxes))
    return _merge_boxes(raw_boxes)


def _obscure_region_irreversibly(bgr_img: np.ndarray, box_xywh: Tuple[int, int, int, int]) -> None:
    """Apply padded coarse block pixelation + strong Gaussian blur in-place."""
    import cv2

    h_img, w_img = bgr_img.shape[:2]
    x, y, w, h = box_xywh
    pad_x = max(2, int(w * 0.12))
    pad_y = max(2, int(h * 0.12))
    x1 = max(0, x - pad_x)
    y1 = max(0, y - pad_y)
    x2 = min(w_img, x + w + pad_x)
    y2 = min(h_img, y + h + pad_y)
    if x2 <= x1 or y2 <= y1:
        return

    roi = bgr_img[y1:y2, x1:x2]
    rw, rh = x2 - x1, y2 - y1
    blocks_x = max(4, min(12, rw // 10))
    blocks_y = max(3, min(10, rh // 10))
    pixelated_small = cv2.resize(roi, (blocks_x, blocks_y), interpolation=cv2.INTER_LINEAR)
    pixelated = cv2.resize(pixelated_small, (rw, rh), interpolation=cv2.INTER_NEAREST)

    kx = max(15, (rw // 3) | 1)
    ky = max(15, (rh // 3) | 1)
    kx = min(kx, 51)
    ky = min(ky, 51)
    blurred = cv2.GaussianBlur(pixelated, (kx, ky), sigmaX=12.0, sigmaY=12.0)
    bgr_img[y1:y2, x1:x2] = blurred


def sanitize_and_redact_image(
    image_bytes: bytes,
    *,
    simulate_failure: bool = False,
) -> PrivacyRedactionOutput:
    """
    Run EXIF stripping + OpenCV face & license-plate redaction.
    Returns fail-closed output cleanly when invalid image or missing detectors occur.
    """
    if simulate_failure:
        return PrivacyRedactionOutput(
            status="failed",
            redacted_jpeg_bytes=None,
            faces_detected=0,
            plates_detected=0,
            face_boxes=[],
            plate_boxes=[],
            redaction_applied=False,
            error_reason="simulated_failure",
        )

    if not image_bytes:
        return PrivacyRedactionOutput(
            status="failed",
            redacted_jpeg_bytes=None,
            faces_detected=0,
            plates_detected=0,
            face_boxes=[],
            plate_boxes=[],
            redaction_applied=False,
            error_reason="empty_image",
        )

    try:
        with Image.open(io.BytesIO(image_bytes)) as opened:
            fmt = str(opened.format or "").upper()
            if fmt and fmt not in _ALLOWED_PIL_FORMATS:
                return PrivacyRedactionOutput(
                    status="failed",
                    redacted_jpeg_bytes=None,
                    faces_detected=0,
                    plates_detected=0,
                    face_boxes=[],
                    plate_boxes=[],
                    redaction_applied=False,
                    error_reason=f"unsupported_image_format:{fmt}",
                )
            transposed = ImageOps.exif_transpose(opened).convert("RGB")
            rgb_arr = np.asarray(transposed, dtype=np.uint8)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        return PrivacyRedactionOutput(
            status="failed",
            redacted_jpeg_bytes=None,
            faces_detected=0,
            plates_detected=0,
            face_boxes=[],
            plate_boxes=[],
            redaction_applied=False,
            error_reason=f"decode_failed:{type(exc).__name__}",
        )

    detectors_ready, detector_err = _ensure_detectors()
    if not detectors_ready:
        logger.warning("Automated CV privacy detectors unavailable: %s", detector_err)
        return PrivacyRedactionOutput(
            status="pending_manual_review",
            redacted_jpeg_bytes=None,
            faces_detected=0,
            plates_detected=0,
            face_boxes=[],
            plate_boxes=[],
            redaction_applied=False,
            error_reason=detector_err,
        )

    try:
        import cv2

        bgr_arr = cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2BGR).copy()
        gray = cv2.cvtColor(bgr_arr, cv2.COLOR_BGR2GRAY)
        cv2.equalizeHist(gray, gray)

        face_boxes = _detect_faces(gray)
        plate_boxes = _detect_plates(gray, face_boxes)

        for box_xywh in face_boxes:
            _obscure_region_irreversibly(bgr_arr, box_xywh)
        for box_xywh in plate_boxes:
            _obscure_region_irreversibly(bgr_arr, box_xywh)

        out_rgb = cv2.cvtColor(bgr_arr, cv2.COLOR_BGR2RGB)
        out_img = Image.fromarray(out_rgb)
        out_buf = io.BytesIO()
        # Save brand-new JPEG without exif= metadata, removing all GPS/camera PII
        out_img.save(out_buf, format="JPEG", quality=85, optimize=True)
        return PrivacyRedactionOutput(
            status="redacted",
            redacted_jpeg_bytes=out_buf.getvalue(),
            faces_detected=len(face_boxes),
            plates_detected=len(plate_boxes),
            face_boxes=face_boxes,
            plate_boxes=plate_boxes,
            redaction_applied=True,
        )
    except Exception as exc:
        logger.exception("Image redaction pipeline failed cleanly")
        return PrivacyRedactionOutput(
            status="failed",
            redacted_jpeg_bytes=None,
            faces_detected=0,
            plates_detected=0,
            face_boxes=[],
            plate_boxes=[],
            redaction_applied=False,
            error_reason=f"redaction_error:{type(exc).__name__}",
        )
