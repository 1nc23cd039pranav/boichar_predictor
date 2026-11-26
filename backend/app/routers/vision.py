"""
vision.py - Dedicated Computer Vision API routes for Classification (Phase 2),
Object Detection (Phase 3A), and Residue Segmentation (Phase 3B).
"""
from __future__ import annotations

import base64
import io
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from PIL import Image, ImageOps

from app.services.classification import classify_residue
from app.services.detection import detect_residues
from app.services.segmentation import segment_field

router = APIRouter(prefix="/api", tags=["Computer Vision"])

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/jpg"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


async def _decode_upload(image: UploadFile) -> np.ndarray:
    if image.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Unsupported image type. Upload JPEG or PNG.")
    raw = await image.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 20 MB upload limit.")
    try:
        with Image.open(io.BytesIO(raw)) as pil:
            clean = ImageOps.exif_transpose(pil).convert("RGB")
            bgr = cv2.cvtColor(np.asarray(clean, dtype=np.uint8), cv2.COLOR_RGB2BGR)
    except Exception:
        arr = np.frombuffer(raw, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None:
        raise HTTPException(status_code=422, detail="Could not decode JPEG/PNG image.")
    return bgr


def _to_b64(bgr: np.ndarray) -> str:
    h, w = bgr.shape[:2]
    longest = max(h, w)
    if longest > 960:
        scale = 960.0 / longest
        bgr = cv2.resize(bgr, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 82])
    return base64.b64encode(buf.tobytes()).decode("utf-8") if ok else ""


@router.post("/classify", summary="Identify residue class from uploaded image")
async def classify_image(
    image: UploadFile = File(...),
    confidence_threshold: Optional[float] = Form(default=None),
):
    bgr = await _decode_upload(image)
    res = classify_residue(bgr, threshold_override=confidence_threshold)
    return {**res, "image_b64": _to_b64(bgr)}


@router.post("/detect", summary="Detect residue, crops, and weeds via YOLO11")
async def detect_image(
    image: UploadFile = File(...),
    conf: float = Form(default=0.25),
):
    bgr = await _decode_upload(image)
    out = detect_residues(bgr, conf=max(0.05, min(0.95, conf)))
    return {**out, "image_b64": _to_b64(bgr)}


@router.post("/segment", summary="Segment crop residue pixels and return mask + SCR")
async def segment_image(image: UploadFile = File(...)):
    bgr = await _decode_upload(image)
    seg = segment_field(bgr)
    mask_bgr = cv2.cvtColor(seg["mask"], cv2.COLOR_GRAY2BGR)
    return {
        "scr": round(float(seg["scr"]), 4),
        "residue_pct": round(float(seg["scr"]) * 100.0, 2),
        "model_used": seg["model_used"],
        "mode": seg["mode"],
        "elapsed_ms": round(float(seg["elapsed_ms"]), 1),
        "original_b64": _to_b64(bgr),
        "overlay_b64": _to_b64(seg["overlay"]),
        "mask_b64": _to_b64(mask_bgr),
        "limitation": (
            "Image pixel coverage ratio (SCR) is not equivalent to physical field biomass coverage "
            "unless geometric scale calibration and bulk density/stubble height are supplied."
        ),
    }
