"""
Modular YOLOv8 Road Damage Detection inference service for SRAMS.

Design guarantees:
- Detects pavement distress classes (`pothole`, `longitudinal_crack`, `transverse_crack`,
  `alligator_crack`) mapped to SRAMS normalized damage taxonomy (`pothole` / `crack`).
- Supports `.onnx` weights via `onnxruntime` or built-in OpenCV `cv2.dnn.readNetFromONNX`,
  and `.pt` weights via `ultralytics.YOLO` when installed.
- Keeps AI inference strictly modular: if weights or runtime are unavailable/disabled,
  citizen reporting succeeds without blocking and reports `status="unavailable"` cleanly.
- Never fabricates detections and never conflates Haar privacy blur with road damage AI.
"""

from dataclasses import asdict, dataclass
import io
import json
import logging
import os
import re
import threading
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from .constants import AI_DAMAGE_MODEL_VERSION, DEFAULT_AI_CLASS_THRESHOLDS

logger = logging.getLogger("srams.ai_damage")

DEFAULT_RDD2022_NAMES: Dict[int, str] = {
    0: "D00",
    1: "D10",
    2: "D20",
    3: "D40",
}

CUSTOM_YOLO_CLASS_NAMES: Dict[int, str] = {
    0: "pothole",
    1: "alligator_cracking",
    2: "lateral_cracking",
    3: "longitudinal_cracking",
}

# Heuristic severity prototype constants (NOT validated by road engineers).
# Bounding-box area percentage is an image-relative proxy, not a physical
# measurement of road damage.
DAMAGE_RISK_SCORES: Dict[int, float] = {
    0: 70.0,  # pothole
    1: 65.0,  # alligator_cracking
    2: 50.0,  # lateral_cracking
    3: 45.0,  # longitudinal_cracking
}

# Class-specific 33rd and 67th percentile area(%) thresholds from training data.
EXTENT_PERCENTILE_THRESHOLDS: Dict[int, Tuple[float, float]] = {
    0: (0.1772, 0.6209),  # pothole
    1: (0.8157, 2.4138),  # alligator_cracking
    2: (0.2446, 0.8261),  # lateral_cracking
    3: (0.5572, 1.7281),  # longitudinal_cracking
}

EXTENT_SCORES: Dict[str, float] = {
    "Small": 10.0,
    "Medium": 50.0,
    "Large": 100.0,
}

# Experimental per-class confidence thresholds derived from exploratory test-set
# curves; recalibrate using validation data before final performance reporting.
DEFAULT_CLASS_CONFIDENCE_THRESHOLDS: Dict[int, float] = dict(DEFAULT_AI_CLASS_THRESHOLDS)

_LABEL_TO_CLASS_ID: Dict[str, int] = {
    "pothole": 0,
    "potholes": 0,
    "d40": 0,
    "alligator_cracking": 1,
    "alligator_crack": 1,
    "alligator crack": 1,
    "d20": 1,
    "lateral_cracking": 2,
    "lateral_crack": 2,
    "transverse_cracking": 2,
    "transverse_crack": 2,
    "transverse crack": 2,
    "d10": 2,
    "longitudinal_cracking": 3,
    "longitudinal_crack": 3,
    "longitudinal crack": 3,
    "d00": 3,
}

_LABEL_NORMALIZATION: Dict[str, Tuple[str, str, str]] = {
    "pothole": ("pothole", "pothole", "High"),
    "potholes": ("pothole", "pothole", "High"),
    "d40": ("pothole", "pothole", "High"),
    "alligator_cracking": ("alligator_cracking", "crack", "Medium"),
    "alligator_crack": ("alligator_crack", "crack", "Medium"),
    "alligator crack": ("alligator_crack", "crack", "Medium"),
    "d20": ("alligator_crack", "crack", "Medium"),
    "lateral_cracking": ("lateral_cracking", "crack", "Medium"),
    "lateral_crack": ("lateral_cracking", "crack", "Medium"),
    "transverse_cracking": ("lateral_cracking", "crack", "Medium"),
    "transverse_crack": ("transverse_crack", "crack", "Medium"),
    "transverse crack": ("transverse_crack", "crack", "Medium"),
    "d10": ("transverse_crack", "crack", "Medium"),
    "longitudinal_cracking": ("longitudinal_cracking", "crack", "Low"),
    "longitudinal_crack": ("longitudinal_crack", "crack", "Low"),
    "longitudinal crack": ("longitudinal_crack", "crack", "Low"),
    "d00": ("longitudinal_crack", "crack", "Low"),
    "crack": ("surface_crack", "crack", "Medium"),
    "surface_crack": ("surface_crack", "crack", "Medium"),
}

_RUNTIME_LOCK = threading.Lock()
_LOADED_RUNTIME_KEY: Optional[Tuple[str, float]] = None
_LOADED_RUNTIME: Optional[Dict[str, Any]] = None


@dataclass
class AiDetectionBox:
    damage_type: str
    damage_category: str
    raw_label: str
    severity: str
    confidence: float
    bbox_norm: List[float]  # [x1, y1, x2, y2] normalized in [0, 1]
    bbox_px: List[int]      # [x1, y1, x2, y2] pixels
    class_id: int = 0
    area_percentage: float = 0.0
    extent: str = "Small"
    severity_score: float = 0.0

    def to_bbox_json(self) -> str:
        return json.dumps(
            {
                "x1": round(self.bbox_norm[0], 4),
                "y1": round(self.bbox_norm[1], 4),
                "x2": round(self.bbox_norm[2], 4),
                "y2": round(self.bbox_norm[3], 4),
                "x1_px": self.bbox_px[0],
                "y1_px": self.bbox_px[1],
                "x2_px": self.bbox_px[2],
                "y2_px": self.bbox_px[3],
                "class_id": int(self.class_id),
                "raw_label": self.raw_label,
                "damage_category": self.damage_category,
                "area_percentage": round(float(self.area_percentage), 4),
                "extent": self.extent,
                "severity_score": round(float(self.severity_score), 2),
            }
        )

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["confidence"] = round(float(self.confidence), 4)
        payload["bbox_norm"] = [round(float(v), 4) for v in self.bbox_norm]
        payload["area_percentage"] = round(float(self.area_percentage), 4)
        payload["severity_score"] = round(float(self.severity_score), 2)
        return payload


@dataclass
class AiInferenceOutput:
    status: str  # completed | no_damage_detected | unavailable | disabled | invalid_image | failed
    model_version: str
    backend: Optional[str]
    inference_ms: float
    image_width: int
    image_height: int
    detections: List[AiDetectionBox]
    error_reason: Optional[str] = None

    def to_api_dict(self) -> Dict[str, Any]:
        return {
            "ai_status": self.status,
            "model_version": self.model_version,
            "backend": self.backend,
            "inference_ms": round(float(self.inference_ms), 2),
            "image_width": self.image_width,
            "image_height": self.image_height,
            "detection_count": len(self.detections),
            "detections": [det.to_dict() for det in self.detections],
            "error_reason": self.error_reason,
        }


def normalize_damage_label(raw_label: str) -> Tuple[str, str, str]:
    """Map model output label (e.g. `pothole`, `alligator_cracking`, `D40`) to SRAMS `(damage_type, category, base_severity)`."""
    cleaned = re.sub(r"[^a-z0-9]+", "_", str(raw_label or "").strip().lower()).strip("_")
    if cleaned in _LABEL_NORMALIZATION:
        return _LABEL_NORMALIZATION[cleaned]
    if "pothole" in cleaned or cleaned == "d40":
        return "pothole", "pothole", "High"
    if "alligator" in cleaned or cleaned == "d20":
        return "alligator_cracking", "crack", "Medium"
    if "lateral" in cleaned or "transverse" in cleaned or cleaned == "d10":
        return "lateral_cracking", "crack", "Medium"
    if "longitudinal" in cleaned or cleaned == "d00":
        return "longitudinal_cracking", "crack", "Low"
    if "crack" in cleaned:
        return cleaned, "crack", "Medium"
    return (cleaned or "road_damage")[:64], "other", "Medium"


def resolve_damage_class_id(raw_label: str, fallback_class_id: Optional[int] = None) -> int:
    """Resolve canonical custom YOLOv8n class ID (0..3) from label or fallback ID."""
    cleaned = re.sub(r"[^a-z0-9]+", "_", str(raw_label or "").strip().lower()).strip("_")
    if cleaned in _LABEL_TO_CLASS_ID:
        return _LABEL_TO_CLASS_ID[cleaned]
    if fallback_class_id is not None and int(fallback_class_id) in DAMAGE_RISK_SCORES:
        return int(fallback_class_id)
    return 0


def calculate_box_area_percentage(
    box_width: float,
    box_height: float,
    image_width: int,
    image_height: int,
) -> float:
    """
    Calculate bounding-box area as a percentage of the original image.
    Note: Bounding-box area is an image-relative proxy, not a physical
    measurement of road damage.
    """
    img_area = float(max(1, int(image_width) * int(image_height)))
    box_area = max(0.0, float(box_width)) * max(0.0, float(box_height))
    return (box_area / img_area) * 100.0


def classify_visual_extent(class_id: int, area_percentage: float) -> str:
    """
    Classify visual extent into Small / Medium / Large using class-specific
    33rd and 67th percentile area(%) thresholds derived from the training dataset.
    """
    p33, p67 = EXTENT_PERCENTILE_THRESHOLDS.get(int(class_id), (0.25, 1.0))
    if area_percentage < p33:
        return "Small"
    if area_percentage <= p67:
        return "Medium"
    return "Large"


def classify_severity_category(severity_score: float) -> str:
    """
    Classify heuristic severity score (0-100) into 4 categories:
        - 0 <= score < 25: Low
        - 25 <= score < 50: Medium
        - 50 <= score < 75: High
        - 75 <= score <= 100: Immediate
    """
    score = float(severity_score)
    if score < 25.0:
        return "Low"
    if score < 50.0:
        return "Medium"
    if score < 75.0:
        return "High"
    return "Immediate"


def compute_heuristic_severity(class_id: int, area_percentage: float) -> Tuple[str, float, str]:
    """
    Compute heuristic road-damage severity from class risk and visual extent.

    Formula:
        severity_score = 0.30 * damage_risk[class_id] + 0.70 * extent_scores[extent]
        - 0 <= score < 25: Low
        - 25 <= score < 50: Medium
        - 50 <= score < 75: High
        - 75 <= score <= 100: Immediate

    IMPORTANT: This severity algorithm is a heuristic prototype and has not yet
    been validated by road engineers. Bounding-box area is an image-relative
    proxy, not a physical measurement of road damage.
    """
    cid = int(class_id) if int(class_id) in DAMAGE_RISK_SCORES else 0
    extent = classify_visual_extent(cid, area_percentage)
    risk = DAMAGE_RISK_SCORES[cid]
    extent_score = EXTENT_SCORES[extent]
    severity_score = round((0.30 * risk) + (0.70 * extent_score), 2)
    category = classify_severity_category(severity_score)
    return extent, severity_score, category


def estimate_damage_severity(
    *,
    damage_type: str,
    damage_category: str,
    base_severity: str,
    confidence: float,
    area_fraction: float,
    class_id: Optional[int] = None,
) -> str:
    """
    Wrapper preserving legacy signature while delegating to the heuristic
    severity prototype (`compute_heuristic_severity`). Does NOT use YOLO
    confidence as severity.
    """
    cid = resolve_damage_class_id(damage_type, fallback_class_id=class_id)
    area_pct = max(0.0, float(area_fraction)) * 100.0
    _, _, category = compute_heuristic_severity(cid, area_pct)
    return category


def letterbox_rgb(
    rgb_img: np.ndarray,
    imgsz: int = 640,
    pad_value: int = 114,
) -> Tuple[np.ndarray, float, int, int]:
    """
    Resize & letterbox an RGB uint8 image to square `(1, 3, imgsz, imgsz)` float32 tensor in `[0, 1]`.
    Returns `(blob_nchw, scale, pad_left, pad_top)`.
    """
    import cv2

    orig_h, orig_w = rgb_img.shape[:2]
    scale = min(float(imgsz) / max(1, orig_w), float(imgsz) / max(1, orig_h))
    new_w = max(1, int(round(orig_w * scale)))
    new_h = max(1, int(round(orig_h * scale)))

    resized = cv2.resize(rgb_img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    pad_w = imgsz - new_w
    pad_h = imgsz - new_h
    pad_left = pad_w // 2
    pad_top = pad_h // 2

    canvas = np.full((imgsz, imgsz, 3), pad_value, dtype=np.uint8)
    canvas[pad_top : pad_top + new_h, pad_left : pad_left + new_w] = resized

    blob = canvas.astype(np.float32) / 255.0
    blob = np.transpose(blob, (2, 0, 1))[None, ...]
    return np.ascontiguousarray(blob), scale, pad_left, pad_top


def decode_yolov8_output(
    raw_output: np.ndarray,
    *,
    orig_w: int,
    orig_h: int,
    scale: float,
    pad_left: int,
    pad_top: int,
    class_names: Dict[int, str],
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.45,
    max_detections: int = 25,
) -> List[AiDetectionBox]:
    """
    Decode raw YOLOv8 head tensor (`(1, 4+C, N)` or `(1, N, 4+C)`) using OpenCV NMS.
    Works identically for ONNX Runtime and OpenCV DNN backends.
    """
    import cv2

    arr = np.asarray(raw_output, dtype=np.float32)
    if arr.ndim == 3:
        arr = arr[0]
    if arr.ndim != 2 or min(arr.shape) < 1:
        return []

    # Ultralytics YOLOv8 ONNX outputs (4 + num_classes, num_anchors), e.g. (8, 8400).
    # Transpose when rows match (4 + C) rather than anchors.
    expected_attrs = 4 + max(1, len(class_names))
    if arr.shape[0] != expected_attrs and arr.shape[1] == expected_attrs:
        pass
    elif arr.shape[0] == expected_attrs or arr.shape[0] < arr.shape[1]:
        arr = arr.T

    num_attrs = arr.shape[1]
    if num_attrs < 5:
        return []

    boxes_cxcywh = arr[:, :4]
    class_probs = arr[:, 4:]

    class_ids = np.argmax(class_probs, axis=1)
    confidences = class_probs[np.arange(len(class_ids)), class_ids]
    keep = confidences >= float(conf_threshold)
    if not np.any(keep):
        return []

    boxes_cxcywh = boxes_cxcywh[keep]
    class_ids = class_ids[keep]
    confidences = confidences[keep]

    xywh_nms: List[List[float]] = []
    decoded_meta: List[Tuple[int, float, int, int, int, int]] = []
    safe_scale = max(scale, 1e-6)

    for (cx, cy, w, h), cls_id, conf in zip(boxes_cxcywh, class_ids, confidences):
        x1 = ((float(cx) - float(w) / 2.0) - pad_left) / safe_scale
        y1 = ((float(cy) - float(h) / 2.0) - pad_top) / safe_scale
        x2 = ((float(cx) + float(w) / 2.0) - pad_left) / safe_scale
        y2 = ((float(cy) + float(h) / 2.0) - pad_top) / safe_scale

        x1_i = max(0, min(orig_w - 1, int(round(x1))))
        y1_i = max(0, min(orig_h - 1, int(round(y1))))
        x2_i = max(0, min(orig_w, int(round(x2))))
        y2_i = max(0, min(orig_h, int(round(y2))))
        bw = x2_i - x1_i
        bh = y2_i - y1_i
        if bw <= 1 or bh <= 1:
            continue

        xywh_nms.append([float(x1_i), float(y1_i), float(bw), float(bh)])
        decoded_meta.append((int(cls_id), float(conf), x1_i, y1_i, x2_i, y2_i))

    if not xywh_nms:
        return []

    scores_list = [m[1] for m in decoded_meta]
    indices = cv2.dnn.NMSBoxes(xywh_nms, scores_list, float(conf_threshold), float(iou_threshold))
    if len(indices) == 0:
        return []

    flat_indices = np.asarray(indices).reshape(-1).tolist()
    img_area = float(max(1, orig_w * orig_h))
    results: List[AiDetectionBox] = []

    for idx in flat_indices[:max_detections]:
        cls_id, conf, x1_i, y1_i, x2_i, y2_i = decoded_meta[idx]
        raw_label = str(class_names.get(cls_id, f"class_{cls_id}"))
        damage_type, damage_category, _ = normalize_damage_label(raw_label)
        canonical_cid = resolve_damage_class_id(raw_label, fallback_class_id=cls_id)
        area_pct = calculate_box_area_percentage(x2_i - x1_i, y2_i - y1_i, orig_w, orig_h)
        extent, severity_score, severity = compute_heuristic_severity(canonical_cid, area_pct)
        results.append(
            AiDetectionBox(
                damage_type=damage_type,
                damage_category=damage_category,
                raw_label=raw_label,
                severity=severity,
                confidence=float(conf),
                bbox_norm=[
                    x1_i / float(orig_w),
                    y1_i / float(orig_h),
                    x2_i / float(orig_w),
                    y2_i / float(orig_h),
                ],
                bbox_px=[x1_i, y1_i, x2_i, y2_i],
                class_id=canonical_cid,
                area_percentage=area_pct,
                extent=extent,
                severity_score=severity_score,
            )
        )

    results.sort(key=lambda item: item.confidence, reverse=True)
    return results


def _load_model_metadata(model_path: str) -> Tuple[int, Dict[int, str], str]:
    stem, _ = os.path.splitext(model_path)
    meta_path = f"{stem}.meta.json"
    imgsz = 800 if os.path.basename(model_path).lower().startswith("best.") else 640
    names = dict(CUSTOM_YOLO_CLASS_NAMES if imgsz == 800 else DEFAULT_RDD2022_NAMES)
    model_version = AI_DAMAGE_MODEL_VERSION
    if os.path.isfile(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as fh:
                meta = json.load(fh)
            if isinstance(meta.get("imgsz"), int) and meta["imgsz"] >= 128:
                imgsz = int(meta["imgsz"])
            if isinstance(meta.get("names"), dict) and meta["names"]:
                names = {int(k): str(v) for k, v in meta["names"].items()}
            if meta.get("model_version"):
                model_version = str(meta["model_version"])[:32]
        except Exception as exc:
            logger.warning("Could not read AI metadata %s: %s", meta_path, exc)
    return imgsz, names, model_version


def resolve_ai_model_path(configured_path: Optional[str]) -> Optional[str]:
    """
    Resolve an existing `.pt` or `.onnx` weight file path if present.
    When an explicit non-empty `configured_path` is provided, look only for that path
    (or its sibling `.pt`/`.onnx` format) so missing test paths fail cleanly rather than
    silently resolving unrelated default weights.
    """
    candidates: List[str] = []
    if configured_path and str(configured_path).strip():
        clean = str(configured_path).strip()
        candidates.append(clean)
        stem, ext = os.path.splitext(clean)
        if ext.lower() == ".onnx":
            candidates.append(f"{stem}.pt")
        elif ext.lower() == ".pt":
            candidates.append(f"{stem}.onnx")
    else:
        backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        default_dir = os.path.join(backend_dir, "ai_models")
        candidates.extend(
            [
                os.path.join(default_dir, "best.pt"),
                os.path.join(default_dir, "best.onnx"),
                os.path.join(default_dir, "rdd2022_yolov8s.onnx"),
                os.path.join(default_dir, "rdd2022_yolov8s.pt"),
            ]
        )

    seen = set()
    for candidate in candidates:
        norm = os.path.abspath(candidate)
        if norm in seen:
            continue
        seen.add(norm)
        if os.path.isfile(norm):
            return norm
    return None


def _get_or_load_runtime(model_path: str) -> Dict[str, Any]:
    global _LOADED_RUNTIME_KEY, _LOADED_RUNTIME
    mtime = os.path.getmtime(model_path)
    key = (os.path.abspath(model_path), mtime)

    with _RUNTIME_LOCK:
        if _LOADED_RUNTIME_KEY == key and _LOADED_RUNTIME is not None:
            return _LOADED_RUNTIME

        imgsz, class_names, model_version = _load_model_metadata(model_path)
        ext = os.path.splitext(model_path)[1].lower()

        if ext == ".onnx":
            # Prefer onnxruntime when installed; fall back to built-in OpenCV DNN ONNX runtime
            try:
                import onnxruntime as ort  # type: ignore

                sess = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
                input_name = sess.get_inputs()[0].name
                runtime = {
                    "backend": "onnxruntime",
                    "session": sess,
                    "input_name": input_name,
                    "imgsz": imgsz,
                    "names": class_names,
                    "model_version": model_version,
                }
                _LOADED_RUNTIME_KEY = key
                _LOADED_RUNTIME = runtime
                return runtime
            except ImportError:
                pass

            import cv2

            net = cv2.dnn.readNetFromONNX(model_path)
            runtime = {
                "backend": "opencv_dnn",
                "net": net,
                "imgsz": imgsz,
                "names": class_names,
                "model_version": model_version,
            }
            _LOADED_RUNTIME_KEY = key
            _LOADED_RUNTIME = runtime
            return runtime

        if ext == ".pt":
            from ultralytics import YOLO  # type: ignore

            model = YOLO(model_path)
            if isinstance(getattr(model, "names", None), dict) and model.names:
                class_names = {int(k): str(v) for k, v in model.names.items()}
            runtime = {
                "backend": "ultralytics",
                "model": model,
                "imgsz": imgsz,
                "names": class_names,
                "model_version": model_version,
            }
            _LOADED_RUNTIME_KEY = key
            _LOADED_RUNTIME = runtime
            return runtime

        raise ValueError(f"Unsupported AI weight extension: {ext}")


def invalidate_ai_runtime_cache() -> None:
    """Clear cached AI runtime session (primarily for tests switching weight paths)."""
    global _LOADED_RUNTIME_KEY, _LOADED_RUNTIME
    with _RUNTIME_LOCK:
        _LOADED_RUNTIME_KEY = None
        _LOADED_RUNTIME = None


def detect_road_damage(
    image_bytes: Optional[bytes],
    *,
    model_path: Optional[str] = None,
    enabled: bool = True,
    conf_threshold: float = 0.20,
    iou_threshold: float = 0.45,
    class_thresholds: Optional[Dict[int, float]] = None,
) -> AiInferenceOutput:
    """
    Run YOLOv8n road damage detection on uploaded image bytes.

    Uses two-stage confidence filtering when per-class thresholds are configured:
    Ultralytics / ONNX decoding runs at a lower global threshold, followed by
    per-class filtering against `class_thresholds` (defaulting to the experimental
    thresholds derived from exploratory test-set curves).
    Fail-safe: returns `status="unavailable"` or `"invalid_image"` rather than crashing uploads.
    """
    if not enabled:
        return AiInferenceOutput(
            status="disabled",
            model_version=AI_DAMAGE_MODEL_VERSION,
            backend=None,
            inference_ms=0.0,
            image_width=0,
            image_height=0,
            detections=[],
            error_reason="ai_damage_disabled",
        )

    if not image_bytes:
        return AiInferenceOutput(
            status="unavailable",
            model_version=AI_DAMAGE_MODEL_VERSION,
            backend=None,
            inference_ms=0.0,
            image_width=0,
            image_height=0,
            detections=[],
            error_reason="no_image",
        )

    try:
        with Image.open(io.BytesIO(image_bytes)) as opened:
            transposed = ImageOps.exif_transpose(opened).convert("RGB")
            rgb_img = np.asarray(transposed, dtype=np.uint8)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        return AiInferenceOutput(
            status="invalid_image",
            model_version=AI_DAMAGE_MODEL_VERSION,
            backend=None,
            inference_ms=0.0,
            image_width=0,
            image_height=0,
            detections=[],
            error_reason=f"decode_failed:{type(exc).__name__}",
        )

    orig_h, orig_w = rgb_img.shape[:2]
    resolved = resolve_ai_model_path(model_path)
    if resolved is None:
        return AiInferenceOutput(
            status="unavailable",
            model_version=AI_DAMAGE_MODEL_VERSION,
            backend=None,
            inference_ms=0.0,
            image_width=orig_w,
            image_height=orig_h,
            detections=[],
            error_reason="model_weights_not_found",
        )

    started = time.perf_counter()
    try:
        runtime = _get_or_load_runtime(resolved)
        backend = str(runtime["backend"])
        imgsz = int(runtime["imgsz"])
        names: Dict[int, str] = runtime["names"]
        model_version = str(runtime["model_version"])

        effective_class_thresholds = (
            {int(k): float(v) for k, v in class_thresholds.items()}
            if class_thresholds is not None
            else dict(DEFAULT_CLASS_CONFIDENCE_THRESHOLDS)
        )
        global_conf = min(
            [float(conf_threshold)]
            + [float(v) for v in effective_class_thresholds.values()]
        )

        if backend == "ultralytics":
            preds = runtime["model"].predict(
                source=rgb_img,
                conf=float(global_conf),
                iou=float(iou_threshold),
                imgsz=imgsz,
                verbose=False,
            )
            detections: List[AiDetectionBox] = []
            if preds and getattr(preds[0], "boxes", None) is not None:
                boxes_obj = preds[0].boxes
                xyxy_list = boxes_obj.xyxy.cpu().numpy()
                confs = boxes_obj.conf.cpu().numpy()
                cls_ids = boxes_obj.cls.cpu().numpy()
                for xyxy, conf, cls_id in zip(xyxy_list, confs, cls_ids):
                    raw_cid = int(cls_id)
                    raw_label = str(names.get(raw_cid, f"class_{raw_cid}"))
                    canonical_cid = resolve_damage_class_id(raw_label, fallback_class_id=raw_cid)
                    min_cls_conf = effective_class_thresholds.get(canonical_cid, float(conf_threshold))
                    if float(conf) < float(min_cls_conf):
                        continue

                    x1_i, y1_i, x2_i, y2_i = [int(round(v)) for v in xyxy]
                    x1_i = max(0, min(orig_w - 1, x1_i))
                    y1_i = max(0, min(orig_h - 1, y1_i))
                    x2_i = max(x1_i + 1, min(orig_w, x2_i))
                    y2_i = max(y1_i + 1, min(orig_h, y2_i))
                    dtype, dcat, _ = normalize_damage_label(raw_label)
                    area_pct = calculate_box_area_percentage(x2_i - x1_i, y2_i - y1_i, orig_w, orig_h)
                    extent, severity_score, sev = compute_heuristic_severity(canonical_cid, area_pct)
                    detections.append(
                        AiDetectionBox(
                            damage_type=dtype,
                            damage_category=dcat,
                            raw_label=raw_label,
                            severity=sev,
                            confidence=float(conf),
                            bbox_norm=[
                                x1_i / float(orig_w),
                                y1_i / float(orig_h),
                                x2_i / float(orig_w),
                                y2_i / float(orig_h),
                            ],
                            bbox_px=[x1_i, y1_i, x2_i, y2_i],
                            class_id=canonical_cid,
                            area_percentage=area_pct,
                            extent=extent,
                            severity_score=severity_score,
                        )
                    )
                detections.sort(key=lambda item: item.confidence, reverse=True)
        else:
            blob, scale, pad_left, pad_top = letterbox_rgb(rgb_img, imgsz=imgsz)
            if backend == "onnxruntime":
                outputs = runtime["session"].run(None, {runtime["input_name"]: blob})
                raw_out = outputs[0]
            else:
                runtime["net"].setInput(blob)
                raw_out = runtime["net"].forward()

            raw_detections = decode_yolov8_output(
                raw_out,
                orig_w=orig_w,
                orig_h=orig_h,
                scale=scale,
                pad_left=pad_left,
                pad_top=pad_top,
                class_names=names,
                conf_threshold=float(global_conf),
                iou_threshold=float(iou_threshold),
            )
            detections = [
                d
                for d in raw_detections
                if float(d.confidence) >= float(effective_class_thresholds.get(d.class_id, conf_threshold))
            ]

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return AiInferenceOutput(
            status="completed" if detections else "no_damage_detected",
            model_version=model_version,
            backend=backend,
            inference_ms=elapsed_ms,
            image_width=orig_w,
            image_height=orig_h,
            detections=detections,
        )
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        logger.warning("AI road damage inference failed (%s): %s", resolved, exc)
        return AiInferenceOutput(
            status="unavailable",
            model_version=AI_DAMAGE_MODEL_VERSION,
            backend=None,
            inference_ms=elapsed_ms,
            image_width=orig_w,
            image_height=orig_h,
            detections=[],
            error_reason=f"inference_error:{type(exc).__name__}",
        )


def detect_road_damage_batch(
    images: Sequence[Optional[bytes]],
    *,
    model_path: Optional[str] = None,
    enabled: bool = True,
    conf_threshold: float = 0.20,
    iou_threshold: float = 0.45,
    class_thresholds: Optional[Dict[int, float]] = None,
) -> List[AiInferenceOutput]:
    """
    Run independent YOLOv8n inference on each uploaded photograph in `images`.
    The underlying model runtime is cached in-process and reused across all frames.
    """
    return [
        detect_road_damage(
            img_bytes,
            model_path=model_path,
            enabled=enabled,
            conf_threshold=conf_threshold,
            iou_threshold=iou_threshold,
            class_thresholds=class_thresholds,
        )
        for img_bytes in images
    ]
