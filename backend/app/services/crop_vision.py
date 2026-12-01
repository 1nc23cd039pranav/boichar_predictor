"""
crop_vision.py - Automatic agricultural crop variety & residue detection from field images.
Combines local EfficientNet-B0 residue classification with Gemini multimodal vision so users
never have to manually pre-select a crop variety before uploading a photo.
"""
from __future__ import annotations

import logging
from typing import Optional

import cv2
import numpy as np
from google.genai import types

from app.schemas import CropType
from app.services.classification import classify_residue
from app.services.gemini_client import (
    GeminiUnavailableError,
    extract_json_object,
    generate_gemini_content,
)

logger = logging.getLogger("biochar.crop_vision")

CATEGORY_TO_CANONICAL: dict[str, tuple[CropType, str]] = {
    "wheat_straw": (CropType.wheat, "Wheat Straw / Stubble"),
    "rice_straw": (CropType.rice, "Rice Paddy Straw"),
    "maize_stover": (CropType.maize, "Maize Stover"),
    "sugarcane_trash": (CropType.sugarcane, "Sugarcane Trash"),
    "rice_husk": (CropType.rice_husk, "Rice Husk"),
    "other_residue": (CropType.unknown, "Mixed / Other Crop Residue"),
}

CROP_DISPLAY_NAMES: dict[str, str] = {
    "wheat": "Wheat Straw / Stubble",
    "rice": "Rice Paddy Straw",
    "maize": "Maize Stover",
    "sugarcane": "Sugarcane Trash",
    "rice_husk": "Rice Husk",
    "unknown": "Mixed / Unclassified Crop Residue",
}

VISION_CLASSIFICATION_PROMPT = """
You are an agronomic computer-vision classifier inspecting a photograph uploaded to a crop-residue & biochar analysis platform.
Examine the image carefully and return strictly valid JSON (no markdown fences) with these exact keys:
{
  "is_crop_or_residue_image": true or false,
  "canonical_crop": "wheat" | "rice" | "maize" | "sugarcane" | "rice_husk" | "unknown",
  "detected_crop_variety": "Concise human-readable crop/variety label e.g. 'Wheat Straw', 'Rice Paddy Straw', 'Maize Stover', 'Sugarcane Trash', 'Rice Husk', 'Mustard Stalks', or 'Non-Agricultural Scene'",
  "residue_type": "e.g. 'Standing harvested stubble', 'Scattered loose straw', 'Milled rice husk pile', 'Chopped maize stalks', or 'None'",
  "confidence": float between 0.0 and 1.0,
  "visual_condition": "1-2 short factual sentences describing visible straw density, color/dryness cues, scorching, or bare soil background in THIS specific image.",
  "non_crop_warning": null or "Short factual warning if the photo is NOT an agricultural crop/residue scene (e.g. portrait, indoor object, blank surface, screenshot) or is too blurry/ambiguous to classify reliably."
}

Rules:
- Choose canonical_crop ONLY from: wheat, rice, maize, sugarcane, rice_husk, unknown.
- Map wheat/barley/oat straw -> "wheat"; paddy/rice straw -> "rice"; corn/maize stalks/cobs -> "maize"; cane trash/leaves -> "sugarcane"; loose rice hulls/chaff -> "rice_husk". For other genuine crops (cotton, mustard, soybean stalks) set canonical_crop to "unknown" and put the true name in detected_crop_variety.
- Be completely honest: if this is NOT crop or agricultural field residue (e.g. indoor desk, document, flat solid test patch with no plant structure), set "is_crop_or_residue_image": false cleanly.
""".strip()


def _encode_vision_jpeg(bgr: np.ndarray, max_dim: int = 1024) -> bytes:
    h, w = bgr.shape[:2]
    longest = max(h, w)
    if longest > max_dim and longest > 0:
        scale = max_dim / float(longest)
        bgr = cv2.resize(
            bgr,
            (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
            interpolation=cv2.INTER_AREA,
        )
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise ValueError("Failed to encode image for multimodal classification")
    return buf.tobytes()


def _map_canonical_crop(raw_val: str) -> CropType:
    cleaned = (raw_val or "").strip().lower().replace(" ", "_")
    alias_map = {
        "wheat": CropType.wheat,
        "wheat_straw": CropType.wheat,
        "rice": CropType.rice,
        "paddy": CropType.rice,
        "rice_straw": CropType.rice,
        "maize": CropType.maize,
        "corn": CropType.maize,
        "maize_stover": CropType.maize,
        "sugarcane": CropType.sugarcane,
        "sugarcane_trash": CropType.sugarcane,
        "rice_husk": CropType.rice_husk,
        "husk": CropType.rice_husk,
    }
    return alias_map.get(cleaned, CropType.unknown)


def auto_detect_crop_and_residue(
    bgr: np.ndarray,
    *,
    explicit_crop: Optional[CropType] = None,
) -> dict:
    """
    Detect crop variety, residue morphology, and image validity automatically.
    Runs local EfficientNet-B0 classifier first and augments with multimodal Gemini Vision
    so distinct crop images get distinct variety, visual condition notes, and confidence.
    """
    # 1) Local EfficientNet-B0 signal (fast CPU baseline / offline backup)
    cls_raw: dict = {}
    local_crop = CropType.unknown
    local_label = "Mixed / Other Crop Residue"
    local_conf = 0.0
    try:
        cls_raw = classify_residue(bgr)
        pred_cat = str(cls_raw.get("predicted_category", "other_residue"))
        local_crop, local_label = CATEGORY_TO_CANONICAL.get(
            pred_cat, (CropType.unknown, pred_cat.replace("_", " ").title())
        )
        local_conf = float(cls_raw.get("confidence", 0.0))
    except Exception as exc:
        logger.debug("Local residue classifier unavailable: %s", exc)

    # 2) Multimodal Gemini Vision analysis for fine-grained crop & non-crop inspection
    vision_data: Optional[dict] = None
    vision_model: Optional[str] = None
    try:
        jpeg_bytes = _encode_vision_jpeg(bgr)
        raw_text, vision_model = generate_gemini_content(
            [
                types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                VISION_CLASSIFICATION_PROMPT,
            ],
            temperature=0.15,
            response_mime_type="application/json",
            timeout_ms=22000,
        )
        vision_data = extract_json_object(raw_text)
    except GeminiUnavailableError as exc:
        logger.info("Gemini multimodal crop vision skipped (fallback to local classifier): %s", exc)
    except Exception as exc:
        logger.warning("Gemini multimodal crop vision error: %s", exc)

    # Combine explicit override (if legacy/API caller provided one) with Vision/Classifier outputs
    if vision_data:
        v_crop = _map_canonical_crop(str(vision_data.get("canonical_crop", "unknown")))
        v_variety = str(vision_data.get("detected_crop_variety") or "").strip() or CROP_DISPLAY_NAMES.get(v_crop.value, "Crop Residue")
        v_residue = str(vision_data.get("residue_type") or "").strip() or "Post-harvest crop residue"
        try:
            v_conf = max(0.0, min(1.0, float(vision_data.get("confidence", 0.7))))
        except (TypeError, ValueError):
            v_conf = 0.7
        is_crop = bool(vision_data.get("is_crop_or_residue_image", True))
        visual_condition = str(vision_data.get("visual_condition") or "").strip()
        warning = vision_data.get("non_crop_warning")
        warning_str = str(warning).strip() if warning and str(warning).lower() not in ("null", "none") else None

        if not is_crop and not warning_str:
            warning_str = (
                "This image does not appear to show post-harvest crop residue or agricultural stubble. "
                "Please upload a clear daylight field photograph for reliable agronomic estimates."
            )

        chosen_crop = explicit_crop if explicit_crop is not None else v_crop
        if explicit_crop is not None and explicit_crop != v_crop and is_crop:
            detected_label = f"{CROP_DISPLAY_NAMES.get(explicit_crop.value, explicit_crop.value)} (Vision saw: {v_variety})"
        else:
            detected_label = v_variety

        return {
            "crop": chosen_crop,
            "detected_crop_variety": detected_label,
            "residue_type": v_residue,
            "detection_confidence": round(v_conf, 4),
            "detection_source": f"gemini_vision ({vision_model})" if vision_model else "gemini_vision",
            "is_crop_image": is_crop,
            "visual_condition": visual_condition,
            "non_crop_warning": warning_str,
            "classification": cls_raw or None,
        }

    # Offline / local EfficientNet-B0 fallback
    chosen_crop = explicit_crop if explicit_crop is not None else local_crop
    if explicit_crop is not None:
        detected_label = CROP_DISPLAY_NAMES.get(explicit_crop.value, explicit_crop.value)
        source = "user_specified+classifier" if cls_raw else "user_specified"
        conf = max(local_conf, 0.5) if cls_raw else 1.0
        is_crop = True
        warning_str = None
    else:
        detected_label = local_label
        source = cls_raw.get("model_version", "efficientnet_b0") if cls_raw else "heuristic_fallback"
        conf = local_conf
        # Simple variance/saturation sanity check when running offline without Gemini
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        tex_std = float(np.std(gray))
        if tex_std < 8.0 or (cls_raw and not cls_raw.get("is_supported", True) and conf < 0.35):
            is_crop = False
            warning_str = (
                "Low visual texture or low residue classifier confidence. "
                "Upload a clear field residue photo (wheat straw, paddy straw, maize stover, cane trash, or rice husk)."
            )
        else:
            is_crop = True
            warning_str = None

    return {
        "crop": chosen_crop,
        "detected_crop_variety": detected_label,
        "residue_type": "Post-harvest crop residue",
        "detection_confidence": round(float(conf), 4),
        "detection_source": source,
        "is_crop_image": is_crop,
        "visual_condition": (
            f"Classifier score {conf:.0%} ({local_label}); live visual inspection unavailable offline."
            if cls_raw
            else "Live visual condition inspection unavailable."
        ),
        "non_crop_warning": warning_str,
        "classification": cls_raw or None,
    }
