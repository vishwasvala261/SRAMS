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

from .constants import AI_DAMAGE_MODEL_VERSION

logger = logging.getLogger("srams.ai_damage")

DEFAULT_RDD2022_NAMES: Dict[int, str] = {
    0: "D00",
    1: "D10",
    2: "D20",
    3: "D40",
}

_LABEL_NORMALIZATION: Dict[str, Tuple[str, str, str]] = {
    "d00": ("longitudinal_crack", "crack", "moderate"),
    "longitudinal_crack": ("longitudinal_crack", "crack", "moderate"),
    "longitudinal crack": ("longitudinal_crack", "crack", "moderate"),
    "d10": ("transverse_crack", "crack", "moderate"),
    "transverse_crack": ("transverse_crack", "crack", "moderate"),
    "transverse crack": ("transverse_crack", "crack", "moderate"),
    "d20": ("alligator_crack", "crack", "high"),
    "alligator_crack": ("alligator_crack", "crack", "high"),
    "alligator crack": ("alligator_crack", "crack", "high"),
    "d40": ("pothole", "pothole", "high"),
    "pothole": ("pothole", "pothole", "high"),
    "potholes": ("pothole", "pothole", "high"),
    "crack": ("surface_crack", "crack", "moderate"),
    "surface_crack": ("surface_crack", "crack", "moderate"),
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
                "raw_label": self.raw_label,
                "damage_category": self.damage_category,
            }
        )

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["confidence"] = round(float(self.confidence), 4)
        payload["bbox_norm"] = [round(float(v), 4) for v in self.bbox_norm]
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
    """Map model output label (e.g. RDD2022 `D40`, `pothole`, `D20`) to SRAMS `(damage_type, category, base_severity)`."""
    cleaned = re.sub(r"[^a-z0-9]+", "_", str(raw_label or "").strip().lower()).strip("_")
    if cleaned in _LABEL_NORMALIZATION:
        return _LABEL_NORMALIZATION[cleaned]
    if "pothole" in cleaned or cleaned == "d40":
        return "pothole", "pothole", "high"
    if "alligator" in cleaned or cleaned == "d20":
        return "alligator_crack", "crack", "high"
    if "crack" in cleaned or cleaned in {"d00", "d10"}:
        return cleaned if "crack" in cleaned else "surface_crack", "crack", "moderate"
    return (cleaned or "road_damage")[:64], "other", "moderate"


def estimate_damage_severity(
    *,
    damage_type: str,
    damage_category: str,
    base_severity: str,
    confidence: float,
    area_fraction: float,
) -> str:
    """Estimate defect severity from class, confidence, and normalized frame coverage."""
    if damage_category == "pothole" or damage_type == "pothole":
        if area_fraction >= 0.08 or (confidence >= 0.85 and area_fraction >= 0.02):
            return "severe"
        if area_fraction >= 0.02 or confidence >= 0.55:
            return "high"
        return "moderate"

    if damage_type == "alligator_crack":
        if area_fraction >= 0.12 or (confidence >= 0.85 and area_fraction >= 0.04):
            return "severe"
        if area_fraction >= 0.035 or confidence >= 0.65:
            return "high"
        return "moderate"

    if damage_category == "crack":
        if area_fraction >= 0.08 or (confidence >= 0.82 and area_fraction >= 0.025):
            return "high"
        if confidence >= 0.40 or area_fraction >= 0.015:
            return "moderate"
        return "low"

    return base_severity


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
        damage_type, damage_category, base_sev = normalize_damage_label(raw_label)
        area_frac = float((x2_i - x1_i) * (y2_i - y1_i)) / img_area
        severity = estimate_damage_severity(
            damage_type=damage_type,
            damage_category=damage_category,
            base_severity=base_sev,
            confidence=conf,
            area_fraction=area_frac,
        )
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
            )
        )

    results.sort(key=lambda item: item.confidence, reverse=True)
    return results


def _load_model_metadata(model_path: str) -> Tuple[int, Dict[int, str], str]:
    stem, _ = os.path.splitext(model_path)
    meta_path = f"{stem}.meta.json"
    imgsz = 640
    names = dict(DEFAULT_RDD2022_NAMES)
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
    Resolve an existing `.onnx` (preferred) or `.pt` weight file path if present.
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
            candidates.insert(0, f"{stem}.onnx")
    else:
        backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        default_dir = os.path.join(backend_dir, "ai_models")
        candidates.extend(
            [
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
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.45,
) -> AiInferenceOutput:
    """
    Run YOLOv8 road damage detection on uploaded image bytes.
    Fail-safe: returns `status="unavailable"` or `"failed"` rather than crashing uploads.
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

        if backend == "ultralytics":
            preds = runtime["model"].predict(
                source=rgb_img,
                conf=float(conf_threshold),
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
                img_area = float(max(1, orig_w * orig_h))
                for xyxy, conf, cls_id in zip(xyxy_list, confs, cls_ids):
                    x1_i, y1_i, x2_i, y2_i = [int(round(v)) for v in xyxy]
                    x1_i = max(0, min(orig_w - 1, x1_i))
                    y1_i = max(0, min(orig_h - 1, y1_i))
                    x2_i = max(x1_i + 1, min(orig_w, x2_i))
                    y2_i = max(y1_i + 1, min(orig_h, y2_i))
                    raw_label = str(names.get(int(cls_id), f"class_{int(cls_id)}"))
                    dtype, dcat, base_sev = normalize_damage_label(raw_label)
                    area_frac = float((x2_i - x1_i) * (y2_i - y1_i)) / img_area
                    sev = estimate_damage_severity(
                        damage_type=dtype,
                        damage_category=dcat,
                        base_severity=base_sev,
                        confidence=float(conf),
                        area_fraction=area_frac,
                    )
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

            detections = decode_yolov8_output(
                raw_out,
                orig_w=orig_w,
                orig_h=orig_h,
                scale=scale,
                pad_left=pad_left,
                pad_top=pad_top,
                class_names=names,
                conf_threshold=float(conf_threshold),
                iou_threshold=float(iou_threshold),
            )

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
