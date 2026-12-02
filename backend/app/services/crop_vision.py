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


def _seg_roi_crop(bgr: np.ndarray, residue_mask: Optional[np.ndarray]) -> Optional[np.ndarray]:
    """Crop tightly (+12% padding) around segmented residue pixels so bare soil/sky does not dilute prediction."""
    if residue_mask is None or residue_mask.shape[:2] != bgr.shape[:2]:
        return None
    ys, xs = np.where(residue_mask > 127)
    if len(ys) < 64:
        return None
    frac = len(ys) / float(bgr.shape[0] * bgr.shape[1])
    if frac < 0.03 or frac > 0.90:
        return None
    h, w = bgr.shape[:2]
    y1, y2 = int(ys.min()), int(ys.max())
    x1, x2 = int(xs.min()), int(xs.max())
    pad_y = max(16, int((y2 - y1) * 0.12))
    pad_x = max(16, int((x2 - x1) * 0.12))
    ry1, ry2 = max(0, y1 - pad_y), min(h, y2 + pad_y + 1)
    rx1, rx2 = max(0, x1 - pad_x), min(w, x2 + pad_x + 1)
    if (ry2 - ry1) < 48 or (rx2 - rx1) < 48:
        return None
    return bgr[ry1:ry2, rx1:rx2]


def _aggregate_prob_votes(views: list[tuple[dict, float]]) -> dict:
    """Weighted probability average across multi-scale crop views."""
    base = views[0][0]
    agg: dict[str, float] = {}
    w_sum = 0.0
    for res, weight in views:
        probs = res.get("probabilities")
        if not probs:
            for alt in res.get("alternatives", []):
                cat = alt.get("category")
                if cat:
                    agg[cat] = agg.get(cat, 0.0) + float(alt.get("confidence", 0.0)) * weight
        else:
            for cat, p in probs.items():
                agg[cat] = agg.get(cat, 0.0) + float(p) * weight
        w_sum += weight

    if not agg or w_sum <= 0:
        return base

    averaged = {k: v / w_sum for k, v in agg.items()}
    ordered = sorted(averaged.items(), key=lambda kv: kv[1], reverse=True)
    top_cat, top_prob = ordered[0]
    thresh = float(base.get("threshold", 0.42))
    supported = top_prob >= thresh
    return {
        **base,
        "predicted_category": top_cat if supported else "unknown",
        "confidence": round(float(top_prob), 4),
        "is_supported": supported,
        "alternatives": [
            {"category": k, "confidence": round(float(v), 4)} for k, v in ordered[:3]
        ],
        "probabilities": {k: round(float(v), 4) for k, v in averaged.items()},
    }


def _multi_crop_classify(bgr: np.ndarray, residue_mask: Optional[np.ndarray] = None) -> dict:
    """
    Ensemble EfficientNet-B0 probabilities across full frame, segmented residue ROI (when available),
    center 68% crop, and optional quadrant tiles so neither sky/soil nor single-tile spikes skew crop detection.
    """
    full = classify_residue(bgr)
    if full.get("model_version") == "untrained-unavailable":
        return full

    h, w = bgr.shape[:2]
    if h < 80 or w < 80:
        return full

    views: list[tuple[dict, float]] = [(full, 1.5)]
    roi = _seg_roi_crop(bgr, residue_mask)
    if roi is not None:
        views.append((classify_residue(roi), 2.1))

    ch, cw = int(h * 0.68), int(w * 0.68)
    y0, x0 = (h - ch) // 2, (w - cw) // 2
    views.append((classify_residue(bgr[y0:y0 + ch, x0:x0 + cw]), 1.25))

    ensembled = _aggregate_prob_votes(views)
    if float(ensembled.get("confidence", 0.0)) < 0.62 or not ensembled.get("is_supported"):
        qh, qw = int(h * 0.56), int(w * 0.56)
        quads = [
            bgr[0:qh, 0:qw],
            bgr[0:qh, w - qw:w],
            bgr[h - qh:h, 0:qw],
            bgr[h - qh:h, w - qw:w],
        ]
        for tile in quads:
            views.append((classify_residue(tile), 0.45))
        ensembled = _aggregate_prob_votes(views)
    return ensembled


def _offline_agronomic_crop_hint(
    bgr: np.ndarray,
    residue_mask: Optional[np.ndarray] = None,
) -> tuple[CropType, str, str, float]:
    """
    Heuristic visual crop cue used strictly when BOTH Gemini Vision and local EfficientNet weights
    are absent or below confidence threshold on a richly textured agricultural scene.
    """
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    if residue_mask is not None and residue_mask.shape[:2] == bgr.shape[:2] and int((residue_mask > 127).sum()) >= 120:
        sel = residue_mask > 127
        mean_h = float(np.mean(h[sel]))
        mean_s = float(np.mean(s[sel]))
        mean_v = float(np.mean(v[sel]))
    else:
        mean_h = float(np.mean(h))
        mean_s = float(np.mean(s))
        mean_v = float(np.mean(v))

    # Warm golden hues (HSV H in 12..28) -> golden wheat / cereal straw
    if 12 <= mean_h <= 28 and mean_s > 60:
        return CropType.wheat, "Wheat Straw / Cereal Stubble (Heuristic Cue)", "Dry golden straw / stubble", 0.58
    # Pale straw with warm chroma (avoid false match on gray/white non-straw backgrounds)
    if mean_v >= 145 and 28 <= mean_s <= 90 and 10 <= mean_h <= 32:
        return CropType.rice, "Rice Paddy Straw (Heuristic Cue)", "Scattered pale straw residue", 0.54
    # Fine high-frequency granular texture -> rice husk / chopped biomass
    if lap_var > 450 and mean_v > 105:
        return CropType.rice_husk, "Milled Husk / Fine Straw (Heuristic Cue)", "Fine granular / fibrous residue", 0.52
    # Darker coarse stover / cane trash
    if mean_h < 16 and mean_v < 130:
        return CropType.maize, "Coarse Stover / Cane Trash (Heuristic Cue)", "Coarse lignified stalks & residue", 0.53
    return CropType.wheat, "Cereal Crop Residue (Heuristic Cue)", "Mixed dry post-harvest residue", 0.50


def auto_detect_crop_and_residue(
    bgr: np.ndarray,
    *,
    explicit_crop: Optional[CropType] = None,
    residue_mask: Optional[np.ndarray] = None,
) -> dict:
    """
    Detect crop variety, residue morphology, and image validity automatically.
    Combines multi-crop/mask-guided EfficientNet-B0 classification with multimodal AI vision
    and genuine texture/color sanity checks (without false non-crop rejection when model files are absent).
    """
    # 1) Local EfficientNet-B0 signal (multi-scale + segmented ROI + flip TTA when available)
    cls_raw: dict = {}
    local_crop = CropType.unknown
    local_label = "Mixed / Other Crop Residue"
    local_conf = 0.0
    pred_cat = "unknown"
    classifier_available = False
    try:
        cls_raw = _multi_crop_classify(bgr, residue_mask=residue_mask)
        classifier_available = cls_raw.get("model_version") != "untrained-unavailable"
        pred_cat = str(cls_raw.get("predicted_category", "unknown"))
        if pred_cat != "unknown":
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

    # Offline / local EfficientNet-B0 + visual texture fallback
    chosen_crop = explicit_crop if explicit_crop is not None else local_crop
    residue_desc = "Post-harvest crop residue"
    if explicit_crop is not None:
        detected_label = CROP_DISPLAY_NAMES.get(explicit_crop.value, explicit_crop.value)
        source = "user_specified+classifier" if classifier_available else "user_specified"
        conf = max(local_conf, 0.5) if classifier_available else 1.0
        is_crop = True
        warning_str = None
    else:
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        channel_std = max(float(np.std(bgr[:, :, c])) for c in range(3))
        tex_std = max(float(np.std(gray)), channel_std)
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        looks_flat_or_non_crop = (
            tex_std < 6.0
            or (
                tex_std < 11.0
                and lap_var < 4.0
                and not (classifier_available and local_conf >= 0.65 and local_crop != CropType.unknown)
            )
        )

        if looks_flat_or_non_crop:
            detected_label = "Low-Texture / Unclear Scene"
            source = cls_raw.get("model_version", "heuristic_fallback") if classifier_available else "texture_guard"
            conf = local_conf if classifier_available else 0.1
            is_crop = False
            warning_str = (
                "Low visual texture or insufficient agricultural detail. "
                "Upload a clear daylight field residue photo (wheat straw, paddy straw, maize stover, cane trash, or rice husk)."
            )
        elif classifier_available and local_conf >= 0.34 and local_crop != CropType.unknown:
            detected_label = local_label
            morph_map = {
                "wheat_straw": "Wheat straw swath / standing stubble",
                "rice_straw": "Scattered paddy straw / field stubble",
                "maize_stover": "Coarse maize stover & cob residue",
                "sugarcane_trash": "Fibrous sugarcane trash & leaf residue",
                "rice_husk": "Milled rice husk / fine chaff",
            }
            residue_desc = morph_map.get(pred_cat, "Post-harvest crop residue")
            source = cls_raw.get("model_version", "efficientnet_b0")
            conf = local_conf
            is_crop = True
            warning_str = None
        elif classifier_available and pred_cat == "other_residue" and local_conf >= 0.52:
            chosen_crop = CropType.unknown
            detected_label = "Other Agronomic Crop Residue (Cotton / Legume / Stalks)"
            residue_desc = "Mixed non-cereal post-harvest crop residue"
            source = cls_raw.get("model_version", "efficientnet_b0")
            conf = local_conf
            is_crop = True
            warning_str = None
        else:
            # Missing classifier weights or ambiguous low-confidence scene: use mask-aware visual cue
            hint_crop, hint_label, hint_morph, hint_conf = _offline_agronomic_crop_hint(bgr, residue_mask=residue_mask)
            if classifier_available and local_conf > hint_conf and local_crop != CropType.unknown:
                chosen_crop = local_crop
                detected_label = local_label
                conf = local_conf
                source = cls_raw.get("model_version", "efficientnet_b0")
            else:
                chosen_crop = hint_crop
                detected_label = hint_label
                residue_desc = hint_morph
                conf = hint_conf
                source = "offline_agronomic_cue"
            is_crop = True
            warning_str = None

    return {
        "crop": chosen_crop,
        "detected_crop_variety": detected_label,
        "residue_type": residue_desc,
        "detection_confidence": round(float(conf), 4),
        "detection_source": source,
        "is_crop_image": is_crop,
        "visual_condition": (
            f"Classifier score {conf:.0%} ({detected_label}); live AI visual description offline."
            if classifier_available
            else f"Detected via visual texture/color cues ({detected_label})."
        ),
        "non_crop_warning": warning_str,
        "classification": cls_raw or None,
    }
