"""
crop_vision.py - Automatic agricultural crop variety & residue detection from field images.
Fuses multi-crop EfficientNet-B0 classification, YOLO11n residue box detection,
ResNet-50 segmentation ROI guidance, and Groq multimodal vision into calibrated predictions.
"""
from __future__ import annotations

import logging
from typing import Optional

import cv2
import numpy as np

from app.schemas import CropType
from app.services.classification import classify_residue
from app.services.detection import detect_residues
from app.services.groq_client import (
    GroqUnavailableError,
    extract_json_object,
    generate_groq_content,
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

CANONICAL_TO_CATEGORY: dict[CropType, str] = {
    CropType.wheat: "wheat_straw",
    CropType.rice: "rice_straw",
    CropType.maize: "maize_stover",
    CropType.sugarcane: "sugarcane_trash",
    CropType.rice_husk: "rice_husk",
}

CROP_DISPLAY_NAMES: dict[str, str] = {
    "wheat": "Wheat Straw / Stubble",
    "rice": "Rice Paddy Straw",
    "maize": "Maize Stover",
    "sugarcane": "Sugarcane Trash",
    "rice_husk": "Rice Husk",
    "unknown": "Mixed / Unclassified Crop Residue",
}

DEFAULT_MORPHOLOGY: dict[str, str] = {
    "wheat": "Wheat straw swath / standing stubble",
    "rice": "Scattered rice paddy straw / bund residue",
    "maize": "Coarse woody maize stover & cob husks",
    "sugarcane": "Fibrous sugarcane trash leaves / bagasse",
    "rice_husk": "Milled rice husk / fine chaff",
    "unknown": "Post-harvest agricultural crop residue",
}

GENERIC_VARIETY_TOKENS = (
    "non-agricultural",
    "unclear",
    "mixed",
    "unclassified",
    "unknown",
    "crop residue",
    "agricultural scene",
)

VISION_CLASSIFICATION_PROMPT_BASE = """Inspect this photo for an agricultural crop-residue & biochar system and return JSON only (no markdown):
{
  "is_crop_or_residue_image": true or false,
  "canonical_crop": "wheat" | "rice" | "maize" | "sugarcane" | "rice_husk" | "unknown",
  "detected_crop_variety": "Specific label e.g. 'Wheat Straw', 'Rice Paddy Straw', 'Maize Stover', 'Sugarcane Trash', 'Rice Husk', 'Mustard Stalks', or 'Non-Agricultural Scene'",
  "residue_type": "e.g. 'Standing stubble', 'Tangled paddy straw pile', 'Coarse corn cobs & stalks', 'Fibrous cane trash', 'Milled rice hulls', or 'None'",
  "confidence": 0.0 to 1.0,
  "visual_condition": "1 short factual sentence describing texture, dryness/moisture cues, scorching, or soil background.",
  "non_crop_warning": null or "Short reason ONLY when is_crop_or_residue_image is false."
}
Visual distinction rules:
- Check non-agricultural scenes FIRST (portraits, animals, produce bowls/market fruit, indoor desks, screenshots, blank backgrounds -> is_crop_or_residue_image=false, canonical_crop="unknown").
- wheat: hollow straight golden stalks, cut cereal stubble rows, crisp golden chaff.
- rice: finer pale-yellow/tan tangled paddy straw or bund/heap straw.
- maize: thick segmented stalks, broad husks, corn cobs/stover.
- sugarcane: long flat fibrous dry cane leaves or shredded bagasse.
- rice_husk: uniform fine boat-shaped milled grain hulls.
- Other real crop residues (cotton, mustard, soybean, pulse stalks): canonical_crop="unknown", exact crop in detected_crop_variety.
- If is_crop_or_residue_image=true, non_crop_warning MUST be null.""".strip()


def _build_vision_prompt(
    cls_raw: dict,
    residue_frac: float,
    det_out: Optional[dict],
) -> str:
    # Keep vision independent of CNN class labels to prevent scale/class anchoring;
    # only share objective pixel cover fraction when segmentation detected meaningful cover.
    del cls_raw, det_out
    if residue_frac >= 0.05:
        return VISION_CLASSIFICATION_PROMPT_BASE + f"\nPixel segmentation note: ~{residue_frac * 100:.0f}% segmented residue cover detected (still verify whether the scene is agricultural first)."
    return VISION_CLASSIFICATION_PROMPT_BASE


def _encode_vision_jpeg(bgr: np.ndarray, max_dim: int = 384) -> bytes:
    h, w = bgr.shape[:2]
    longest = max(h, w)
    if longest > max_dim and longest > 0:
        scale = max_dim / float(longest)
        bgr = cv2.resize(
            bgr,
            (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
            interpolation=cv2.INTER_AREA,
        )
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 78])
    if not ok:
        raise ValueError("Failed to encode image for multimodal classification")
    return buf.tobytes()


def _map_canonical_crop(raw_val: str) -> CropType:
    cleaned = (raw_val or "").strip().lower().replace("-", "_").replace(" ", "_")
    alias_map = {
        "wheat": CropType.wheat,
        "wheat_straw": CropType.wheat,
        "barley": CropType.wheat,
        "rice": CropType.rice,
        "paddy": CropType.rice,
        "paddy_straw": CropType.rice,
        "rice_straw": CropType.rice,
        "maize": CropType.maize,
        "corn": CropType.maize,
        "corn_cobs": CropType.maize,
        "maize_stover": CropType.maize,
        "sugarcane": CropType.sugarcane,
        "sugar_cane": CropType.sugarcane,
        "sugarcane_trash": CropType.sugarcane,
        "bagasse": CropType.sugarcane,
        "rice_husk": CropType.rice_husk,
        "paddy_husk": CropType.rice_husk,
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


def _yolo_straw_roi_crop(bgr: np.ndarray, det_out: Optional[dict]) -> Optional[np.ndarray]:
    """Crop around top straw_residue YOLO detection box (+10% margin) when high-confidence box exists."""
    if not det_out or not det_out.get("available"):
        return None
    straw_boxes = [
        d for d in (det_out.get("detections") or [])
        if str(d.get("class_name", "")).lower() == "straw_residue" and float(d.get("confidence", 0.0)) >= 0.45
    ]
    if not straw_boxes:
        return None
    top_box = max(straw_boxes, key=lambda d: float(d.get("confidence", 0.0)))
    bbox = top_box.get("bbox_norm")
    if not bbox or len(bbox) != 4:
        return None
    h, w = bgr.shape[:2]
    x1, y1, x2, y2 = bbox
    bx1, by1 = int(x1 * w), int(y1 * h)
    bx2, by2 = int(x2 * w), int(y2 * h)
    bw, bh = bx2 - bx1, by2 - by1
    if bw < 36 or bh < 36 or (bw * bh) >= 0.85 * w * h:
        return None
    pad_x, pad_y = max(10, int(bw * 0.10)), max(10, int(bh * 0.10))
    return bgr[max(0, by1 - pad_y):min(h, by2 + pad_y), max(0, bx1 - pad_x):min(w, bx2 + pad_x)]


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


def _multi_crop_classify(
    bgr: np.ndarray,
    residue_mask: Optional[np.ndarray] = None,
    det_out: Optional[dict] = None,
) -> dict:
    """
    Ensemble EfficientNet-B0 probabilities across full frame, YOLO straw ROI, segmented residue ROI,
    center 68% crop, and quadrant tiles when confidence is borderline.
    """
    full = classify_residue(bgr)
    if full.get("model_version") == "untrained-unavailable":
        return full

    h, w = bgr.shape[:2]
    if h < 80 or w < 80:
        return full

    views: list[tuple[dict, float]] = [(full, 1.4)]
    roi = _seg_roi_crop(bgr, residue_mask)
    if roi is not None:
        views.append((classify_residue(roi), 2.0))

    y_roi = _yolo_straw_roi_crop(bgr, det_out)
    if y_roi is not None:
        views.append((classify_residue(y_roi), 1.65))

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
    """Heuristic visual crop cue used when Groq Vision or trained weights cannot isolate a specific class."""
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

    if 12 <= mean_h <= 28 and mean_s > 60:
        return CropType.wheat, "Wheat Straw / Cereal Stubble (Heuristic Cue)", "Dry golden straw / stubble", 0.58
    if mean_v >= 145 and 28 <= mean_s <= 90 and 10 <= mean_h <= 32:
        return CropType.rice, "Rice Paddy Straw (Heuristic Cue)", "Scattered pale straw residue", 0.54
    if lap_var > 450 and mean_v > 105:
        return CropType.rice_husk, "Milled Husk / Fine Straw (Heuristic Cue)", "Fine granular / fibrous residue", 0.52
    if mean_h < 16 and mean_v < 130:
        return CropType.maize, "Coarse Stover / Cane Trash (Heuristic Cue)", "Coarse lignified stalks & residue", 0.53
    return CropType.wheat, "Cereal Crop Residue (Heuristic Cue)", "Mixed dry post-harvest residue", 0.50


def _fuse_vision_and_classifier(
    *,
    v_crop: CropType,
    v_variety: str,
    v_residue: str,
    v_conf: float,
    vision_model: Optional[str],
    classifier_available: bool,
    cls_raw: dict,
    local_crop: CropType,
    local_label: str,
    local_conf: float,
) -> tuple[CropType, str, str, float, str]:
    """
    Combine domain-trained EfficientNet-B0 probabilities with Groq multimodal classification.
    Returns (final_crop, final_variety, final_residue, final_conf, source_label).
    """
    model_tag = vision_model or "groq_vision"
    if not classifier_available:
        return v_crop, v_variety, v_residue, v_conf, f"groq_vision ({model_tag})"

    probs: dict[str, float] = cls_raw.get("probabilities") or {}
    pred_cat = str(cls_raw.get("predicted_category", "unknown"))

    # Case 1: Both agree on a canonical crop -> calibrated confidence boost
    if v_crop != CropType.unknown and local_crop == v_crop:
        fused_conf = min(0.98, 0.52 * v_conf + 0.48 * local_conf + 0.12)
        variety_out = (
            v_variety
            if v_variety and not any(tok in v_variety.lower() for tok in ("non-agricultural", "unclear", "unknown"))
            else local_label
        )
        return v_crop, variety_out, v_residue, fused_conf, f"ensemble (efficientnet_b0 + {model_tag})"

    # Case 2: Vision returned unknown/generic while EfficientNet-B0 confidently recognizes a primary residue
    is_generic_v = not v_variety or any(tok in v_variety.lower() for tok in GENERIC_VARIETY_TOKENS)
    if v_crop == CropType.unknown:
        if local_crop != CropType.unknown and local_conf >= 0.48 and (is_generic_v or local_conf >= 0.64):
            morph = v_residue if (v_residue and v_residue.lower() != "none") else DEFAULT_MORPHOLOGY[local_crop.value]
            return (
                local_crop,
                local_label,
                morph,
                min(0.95, max(local_conf, 0.58 * local_conf + 0.42 * v_conf)),
                f"ensemble (efficientnet_b0 + {model_tag})",
            )
        if pred_cat == "other_residue" and local_conf >= 0.55 and is_generic_v:
            return CropType.unknown, "Other Agronomic Crop Residue", v_residue, max(v_conf, local_conf), f"ensemble ({model_tag} + efficientnet_b0)"
        return v_crop, v_variety, v_residue, v_conf, f"groq_vision ({model_tag})"

    # Case 3: Disagreement between two specific primary crops -> weighted log/prob vote
    v_cat = CANONICAL_TO_CATEGORY.get(v_crop)
    cnn_prob_for_v = float(probs.get(v_cat, 0.0)) if v_cat else 0.0
    if local_crop != CropType.unknown and local_conf >= 0.48:
        cnn_top_score = 0.58 * local_conf
        vlm_top_score = 0.58 * cnn_prob_for_v + 0.42 * v_conf
        if cnn_top_score > vlm_top_score and local_conf >= 0.65:
            morph = v_residue if (v_residue and v_residue.lower() != "none") else DEFAULT_MORPHOLOGY[local_crop.value]
            return (
                local_crop,
                local_label,
                morph,
                min(0.93, 0.62 * local_conf + 0.38 * (1.0 - max(0.0, v_conf - 0.5))),
                f"ensemble (efficientnet_b0 override + {model_tag})",
            )
        fused_conf = max(0.55, 0.55 * v_conf + 0.45 * cnn_prob_for_v)
        return v_crop, v_variety, v_residue, fused_conf, f"ensemble ({model_tag} + efficientnet_b0)"

    return v_crop, v_variety, v_residue, v_conf, f"groq_vision ({model_tag})"


def auto_detect_crop_and_residue(
    bgr: np.ndarray,
    *,
    explicit_crop: Optional[CropType] = None,
    residue_mask: Optional[np.ndarray] = None,
    det_out: Optional[dict] = None,
) -> dict:
    """
    Detect crop variety, residue morphology, and image validity automatically.
    Combines YOLO11n residue detection, multi-crop/ROI EfficientNet-B0 classification,
    and Groq multimodal vision into one calibrated result.
    """
    if det_out is None:
        try:
            det_out = detect_residues(bgr, conf=0.22)
        except Exception as exc:
            logger.debug("YOLO detector unavailable: %s", exc)
            det_out = None

    has_straw_box = bool(
        det_out
        and det_out.get("available")
        and any(
            str(d.get("class_name", "")).lower() == "straw_residue"
            and float(d.get("confidence", 0.0)) >= 0.55
            for d in (det_out.get("detections") or [])
        )
    )

    cls_raw: dict = {}
    local_crop = CropType.unknown
    local_label = "Mixed / Other Crop Residue"
    local_conf = 0.0
    pred_cat = "unknown"
    classifier_available = False
    try:
        cls_raw = _multi_crop_classify(bgr, residue_mask=residue_mask, det_out=det_out)
        classifier_available = cls_raw.get("model_version") != "untrained-unavailable"
        pred_cat = str(cls_raw.get("predicted_category", "unknown"))
        if pred_cat != "unknown":
            local_crop, local_label = CATEGORY_TO_CANONICAL.get(
                pred_cat, (CropType.unknown, pred_cat.replace("_", " ").title())
            )
        local_conf = float(cls_raw.get("confidence", 0.0))
    except Exception as exc:
        logger.debug("Local residue classifier unavailable: %s", exc)

    residue_frac = (
        float((residue_mask > 127).mean())
        if (residue_mask is not None and residue_mask.shape[:2] == bgr.shape[:2])
        else 0.0
    )

    # Multimodal Groq Vision with compact priors
    vision_data: Optional[dict] = None
    vision_model: Optional[str] = None
    try:
        jpeg_bytes = _encode_vision_jpeg(bgr)
        vision_prompt = _build_vision_prompt(cls_raw, residue_frac, det_out)
        raw_text, vision_model = generate_groq_content(
            vision_prompt,
            image_bytes=jpeg_bytes,
            image_mime_type="image/jpeg",
            temperature=0.12,
            response_mime_type="application/json",
            timeout_ms=18000,
        )
        vision_data = extract_json_object(raw_text)
    except GroqUnavailableError as exc:
        logger.info("Groq multimodal crop vision skipped (fallback to local classifier): %s", exc)
    except Exception as exc:
        logger.warning("Groq multimodal crop vision error: %s", exc)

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
        warning_str = (
            str(warning).strip()
            if warning and str(warning).strip().lower() not in ("null", "none", "none.", "n/a", "na", "false", "")
            else None
        )

        # Override false non-crop rejection only with strong multimodal local field evidence
        if (
            not is_crop
            and classifier_available
            and local_crop != CropType.unknown
            and local_conf >= 0.70
            and (residue_frac >= 0.04 or has_straw_box)
        ):
            is_crop = True
            v_crop = local_crop
            v_variety = local_label
            v_residue = DEFAULT_MORPHOLOGY.get(local_crop.value, "Post-harvest crop residue")
            v_conf = local_conf
            warning_str = None

        source = f"groq_vision ({vision_model})" if vision_model else "groq_vision"
        if is_crop:
            warning_str = None
            v_crop, v_variety, v_residue, v_conf, source = _fuse_vision_and_classifier(
                v_crop=v_crop,
                v_variety=v_variety,
                v_residue=v_residue,
                v_conf=v_conf,
                vision_model=vision_model,
                classifier_available=classifier_available,
                cls_raw=cls_raw,
                local_crop=local_crop,
                local_label=local_label,
                local_conf=local_conf,
            )
            if v_crop == CropType.unknown and "non-agricultural" in v_variety.lower():
                hint_crop, hint_label, hint_morph, hint_conf = _offline_agronomic_crop_hint(bgr, residue_mask=residue_mask)
                v_crop = hint_crop
                v_variety = hint_label
                v_residue = hint_morph
                v_conf = max(v_conf, hint_conf)
        elif not warning_str:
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
            "detection_source": source,
            "is_crop_image": is_crop,
            "visual_condition": visual_condition,
            "non_crop_warning": warning_str,
            "classification": cls_raw or None,
            "detection": det_out,
        }

    # Offline / rate-limited fallback: domain EfficientNet-B0 + YOLO + visual texture guard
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
        classifier_confident = classifier_available and (
            (local_crop != CropType.unknown and local_conf >= 0.42)
            or (pred_cat == "other_residue" and local_conf >= 0.68 and residue_frac >= 0.08)
        )
        looks_flat_or_non_crop = (
            (tex_std < 4.5 or (tex_std < 8.5 and lap_var < 2.0))
            and residue_frac < 0.03
            and not classifier_confident
        )
        # When domain EfficientNet-B0 weights are mounted and gave NO confident residue class,
        # reject non-residue / non-crop photos cleanly instead of forcing "wheat" heuristics.
        lacks_local_residue_evidence = (
            classifier_available
            and not classifier_confident
            and not (has_straw_box and residue_frac >= 0.15)
        )

        if looks_flat_or_non_crop or lacks_local_residue_evidence:
            chosen_crop = CropType.unknown
            detected_label = "Low-Texture / Non-Residue Scene" if looks_flat_or_non_crop else "Unrecognized / Non-Residue Scene"
            source = cls_raw.get("model_version", "texture_guard") if classifier_available else "texture_guard"
            conf = local_conf if classifier_available else 0.1
            is_crop = False
            warning_str = (
                "Low visual texture or insufficient agricultural residue detail. "
                "Upload a clear daylight field residue photo (wheat straw, paddy straw, maize stover, cane trash, or rice husk)."
            )
        elif classifier_available and local_conf >= 0.38 and local_crop != CropType.unknown:
            detected_label = local_label
            residue_desc = DEFAULT_MORPHOLOGY.get(local_crop.value, "Post-harvest crop residue")
            source = cls_raw.get("model_version", "efficientnet_b0")
            conf = local_conf
            is_crop = True
            warning_str = None
        elif classifier_available and pred_cat == "other_residue" and local_conf >= 0.55:
            chosen_crop = CropType.unknown
            detected_label = "Other Agronomic Crop Residue (Cotton / Legume / Stalks)"
            residue_desc = "Mixed non-cereal post-harvest crop residue"
            source = cls_raw.get("model_version", "efficientnet_b0")
            conf = local_conf
            is_crop = True
            warning_str = None
        else:
            hint_crop, hint_label, hint_morph, hint_conf = _offline_agronomic_crop_hint(bgr, residue_mask=residue_mask)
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
        "detection": det_out,
    }
