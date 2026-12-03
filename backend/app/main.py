"""
main.py - FastAPI application entry point.

Endpoints:
  GET  /health           – liveness check
  GET  /api/model-info   – model versions and run mode
  POST /api/analyze      – full pipeline: calibrate → segment → spectrum → pyrolysis → advisory
  POST /api/report       – generate PDF report from analysis result

Design decisions:
  - Models loaded once at startup; CPU fallback when CUDA unavailable.
  - File size limited to 20 MB; accepted types: JPEG, PNG.
  - No image retention beyond the request (no disk writes of user images).
  - CORS enabled for the Vite dev server origin.
  - All errors use structured JSON with a `detail` field.
"""
from __future__ import annotations

import base64
import io
import logging
import os
import time
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Literal, Optional

import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, JSONResponse

from app.config import (
    DEFAULT_AREA_M2, DEFAULT_HEIGHT_M, HEIGHT_DEFAULTS,
    SEG_MODEL_VERSION, SPECTRAL_MODEL_VERSION, REGRESSION_MODEL_VERSION,
    CORS_ORIGINS,
    DEFAULT_CARBON_PRICE_INR_PER_TCO2E, SOIL_TYPES,
)
from app.schemas import (
    AnalysisResponse, CalibrationResult, ClassificationSummary, CropType,
    DetectionSummary, HealthResponse, ModelInfoResponse,
    PyrolysisResult, ReportRequest, RunMode, SegmentationResult, SpectralBand,
    SpectralResult, YieldRange, AdvisoryResult, AnalysisLog,
)
from app.services.calibration  import detect_and_calibrate
from app.services.crop_vision  import auto_detect_crop_and_residue
from app.services.segmentation  import segment_field
from app.services.spectral_gan  import predict_spectrum
from app.services.pyrolysis     import compute_yield
from app.services.ai_advisor     import get_advisory
from app.services.report        import generate_report
from app.services.evidence     import get_evidence_summary
from app.services.analysis_log import initialize_database, list_analyses, save_analysis
from app.services.image_quality import assess_image_quality
from app.db.database import check_db_health, init_db
from app.routers import auth as auth_router
from app.routers.auth import get_current_user
from app.routers import biomass as biomass_router
from app.routers import dashboard as dashboard_router
from app.routers import carbon as carbon_router
from app.routers import vision as vision_router
from app.routers import modeling as modeling_router
from app.routers import fields as fields_router
from app.routers import admin as admin_router
from app.routers import farmer_chat as farmer_chat_router

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("main")

MAX_UPLOAD_BYTES  = 20 * 1024 * 1024   # 20 MB
ALLOWED_TYPES     = {"image/jpeg", "image/png", "image/jpg"}
ALLOWED_EXTENSION = {".jpg", ".jpeg", ".png"}
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_REQUESTS = 20
_request_times: dict[str, deque[float]] = defaultdict(deque)


# ---------------------------------------------------------------------------
# Lifespan (model loading)
# ---------------------------------------------------------------------------

MAX_IMAGE_DIMENSION = 1280  # Resize any side > this before processing (pixels)


def _resize_for_pipeline(bgr: np.ndarray) -> np.ndarray:
    """Down-scale large images to MAX_IMAGE_DIMENSION on the longest side.

    Phone photos are often 4000×3000+. Processing them at native resolution
    makes calibration contour detection and segmentation very slow on CPU.
    1280 px on the longest side preserves enough detail for all pipeline stages.
    """
    h, w = bgr.shape[:2]
    longest = max(h, w)
    if longest <= MAX_IMAGE_DIMENSION:
        return bgr
    scale = MAX_IMAGE_DIMENSION / longest
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    return cv2.resize(bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up – loading models and warming up pipeline…")
    initialize_database()
    from app.routers.auth import initialize_users_table, seed_admin_if_missing
    initialize_users_table()
    init_db()
    check_db_health()
    seed_admin_if_missing()
    try:
        from app.services.checkpoint_sync import ensure_checkpoints_available
        ensure_checkpoints_available()
    except Exception as exc:
        logger.warning("Checkpoint sync skipped: %s", exc)
    # Warm-up: pre-load segmentation + spectral models at startup so the
    # first real request does not pay the cold-start penalty.
    try:
        from app.services.segmentation import _load_model as _seg_load
        _seg_load("cpu")
        logger.info("Segmentation model warm-up complete.")
    except Exception as exc:
        logger.warning("Segmentation warm-up skipped: %s", exc)
    try:
        from app.services.spectral_gan import _load_models as _spec_load
        _spec_load("cpu")
        logger.info("Spectral models warm-up complete.")
    except Exception as exc:
        logger.warning("Spectral warm-up skipped: %s", exc)
    yield
    logger.info("Shutting down.")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Agri-Residue Biochar Platform",
    version="0.1.0",
    description=(
        "Smartphone-based spectral reconstruction for biochar yield forecasting "
        "and crop-residue management. All outputs are ESTIMATED / SIMULATED "
        "unless stated otherwise."
    ),
    lifespan=lifespan,
)

# Register routers (legacy /api/analyses route remains preserved below)
app.include_router(auth_router.router)
app.include_router(biomass_router.router)
app.include_router(dashboard_router.router)
app.include_router(carbon_router.router)
app.include_router(vision_router.router)
app.include_router(modeling_router.router)
app.include_router(fields_router.router)
app.include_router(admin_router.router)
app.include_router(farmer_chat_router.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _decode_image(raw: bytes) -> np.ndarray:
    """Decode JPEG/PNG in memory while stripping EXIF metadata."""
    try:
        from PIL import Image, ImageOps
        with Image.open(io.BytesIO(raw)) as pil_img:
            pil_clean = ImageOps.exif_transpose(pil_img).convert("RGB")
            rgb_arr = np.asarray(pil_clean, dtype=np.uint8)
            return cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2BGR)
    except Exception:
        arr = np.frombuffer(raw, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is None:
            raise HTTPException(status_code=422, detail="Could not decode image. Send a valid JPEG or PNG.")
        return bgr


def _encode_b64(bgr: np.ndarray, fmt: str = ".jpg", max_dim: int = 960) -> str:
    """Encode a BGR image to a base-64 JPEG string.

    Images are downscaled to at most `max_dim` pixels on the longest side
    before encoding so the browser receives compact previews rather than
    multi-megapixel blobs that are slow to transfer and render.
    """
    h, w = bgr.shape[:2]
    longest = max(h, w)
    if longest > max_dim:
        scale = max_dim / longest
        bgr = cv2.resize(bgr, (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
                         interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(fmt, bgr, [cv2.IMWRITE_JPEG_QUALITY, 82])
    if not ok:
        return ""
    return base64.b64encode(buf.tobytes()).decode("utf-8")


def _enforce_rate_limit(client_host: str) -> None:
    now = time.monotonic()
    requests = _request_times[client_host]
    while requests and now - requests[0] > RATE_LIMIT_WINDOW_SECONDS:
        requests.popleft()
    if len(requests) >= RATE_LIMIT_REQUESTS:
        raise HTTPException(status_code=429, detail="Too many analysis requests. Try again in a minute.")
    requests.append(now)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health():
    return HealthResponse()


@app.get("/api/model-info", response_model=ModelInfoResponse, tags=["System"])
async def model_info():
    from pathlib import Path
    from app.config import CHECKPOINT_DIR
    seg_exists     = (CHECKPOINT_DIR / "seg_resnet50.pt").exists()
    spectral_exists = (CHECKPOINT_DIR / "spectral_gan.pt").exists()
    mode = RunMode.full if (seg_exists and spectral_exists) else RunMode.demo
    return ModelInfoResponse(
        seg_model=SEG_MODEL_VERSION,
        spectral_model=SPECTRAL_MODEL_VERSION,
        regression_model=REGRESSION_MODEL_VERSION,
        mode=mode,
        evidence=get_evidence_summary(),
    )


@app.get("/api/analyses", response_model=list[AnalysisLog], tags=["Analysis"])
async def analyses(limit: int = 50, user: Optional[dict] = Depends(get_current_user)):
    """Return analysis logs strictly scoped to the authenticated user (or anonymous session logs when logged out)."""
    if user and user.get("role") == "admin":
        return list_analyses(limit)
    if user:
        return list_analyses(limit, user_id=user["id"])
    return list_analyses(limit, anonymous_only=True)


@app.post("/api/analyze", response_model=AnalysisResponse, tags=["Analysis"])
async def analyze(
    request: Request,
    image:          UploadFile = File(..., description="Field photograph (JPEG/PNG, max 20 MB)"),
    crop:           Optional[str] = Form(default="auto", description="Optional canonical crop or 'auto' for visual crop detection"),
    area_m2:        float      = Form(default=DEFAULT_AREA_M2, ge=0.01, le=10000.0),
    stubble_height: Optional[float] = Form(default=None, ge=0.01, le=5.0),
    moisture_override: Optional[float] = Form(default=None, ge=0.0, lt=1.0),
    pyrolysis_temperature_c: float = Form(default=500.0, ge=300.0, le=800.0),
    kiln_type: Literal["retort", "kontiki", "batch"] = Form(default="retort"),
    residue_density_kg_m3: Optional[float] = Form(default=None, ge=1.0, le=2000.0),
    carbon_price_inr_per_tco2e: float = Form(default=DEFAULT_CARBON_PRICE_INR_PER_TCO2E, ge=0.0, le=100000.0),
    soil_type: Optional[str] = Form(default=None),
    soil_ph: Optional[float] = Form(default=None, ge=3.0, le=11.0),
    next_crop: Optional[str] = Form(default=None, max_length=80),
    language: str = Form(default="en", max_length=32),
    user: Optional[dict] = Depends(get_current_user),
):
    t_total = time.perf_counter()
    _enforce_rate_limit(request.client.host if request.client else "unknown")

    explicit_crop: Optional[CropType] = None
    crop_param = (crop or "auto").strip().lower()
    if crop_param and crop_param != "auto":
        try:
            explicit_crop = CropType(crop_param)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Unsupported crop '{crop}'. Omit 'crop' or pass 'auto' for automatic detection.",
            ) from exc

    # ---- File validation ----
    if image.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{image.content_type}'. Use JPEG or PNG."
        )
    raw = await image.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({len(raw)//1024} KB). Maximum is 20 MB."
        )

    bgr = _decode_image(raw)
    quality = assess_image_quality(bgr)
    # Resize to at most 1280 px on the longest side before any processing.
    # This has no meaningful accuracy impact and cuts CPU time by 4–9× on
    # typical smartphone photos (4 MP → ~1 MP).
    bgr = _resize_for_pipeline(bgr)

    # ---- Stage 1: Calibration ----
    t1 = time.perf_counter()
    cal_out = detect_and_calibrate(bgr)
    logger.info("Calibration: detected=%s, px/cm=%.1f, elapsed=%.1f ms",
                cal_out.detected, cal_out.pixels_per_cm, cal_out.elapsed_ms)

    if cal_out.detected and cal_out.warped_image is not None:
        field_image = cal_out.warped_image
    else:
        field_image = bgr   # use original if card not found

    cal_result = CalibrationResult(
        pixels_per_cm=cal_out.pixels_per_cm if cal_out.detected else 0.0,
        detected=cal_out.detected,
        confidence=cal_out.confidence,
        failure_reason=cal_out.failure_reason or None,
        illumination_method=cal_out.illumination_method,
    )

    # ---- Stage 2: Segmentation ----
    t2 = time.perf_counter()
    seg_out = segment_field(field_image)
    logger.info("Segmentation: SCR=%.3f, mode=%s, elapsed=%.1f ms",
                seg_out["scr"], seg_out["mode"], seg_out["elapsed_ms"])

    seg_result = SegmentationResult(
        scr=seg_out["scr"],
        model_used=seg_out["model_used"],
        mode=RunMode(seg_out["mode"]),
    )

    # ---- Stage 2b: Automatic Crop Variety & Residue Vision Detection (ROI + color-calibrated) ----
    vision_out = auto_detect_crop_and_residue(
        field_image,
        explicit_crop=explicit_crop,
        residue_mask=seg_out["mask"],
    )
    crop_enum: CropType = vision_out["crop"]
    crop_str = crop_enum.value
    detected_variety = vision_out["detected_crop_variety"]
    residue_type = vision_out["residue_type"]
    det_conf = vision_out["detection_confidence"]
    det_source = vision_out["detection_source"]
    is_crop_image = vision_out["is_crop_image"]
    visual_condition = vision_out["visual_condition"]
    non_crop_warning = vision_out["non_crop_warning"]

    base_h = HEIGHT_DEFAULTS.get(crop_str, DEFAULT_HEIGHT_M)
    h_stubble = stubble_height or base_h

    cls_summary: Optional[ClassificationSummary] = None
    cls_raw = vision_out.get("classification")
    if cls_raw:
        try:
            cls_summary = ClassificationSummary(
                predicted_category=cls_raw["predicted_category"],
                confidence=cls_raw["confidence"],
                is_supported=cls_raw["is_supported"],
                alternatives=cls_raw.get("alternatives", []),
                model_version=cls_raw.get("model_version", "unknown"),
                note=cls_raw.get("note", ""),
            )
        except Exception as exc:
            logger.debug("Optional classification summary skipped: %s", exc)
    det_summary: Optional[DetectionSummary] = None
    det_raw = vision_out.get("detection")
    if isinstance(det_raw, dict):
        try:
            det_summary = DetectionSummary(
                available=bool(det_raw.get("available")),
                model_used=str(det_raw.get("model_used") or "unavailable"),
                instance_count=int(det_raw.get("instance_count") or 0),
                detections=list(det_raw.get("detections") or [])[:25],
                note=str(det_raw.get("note") or ""),
            )
        except Exception as exc:
            logger.debug("Optional detection summary skipped: %s", exc)

    # ---- Stage 3: Spectral reconstruction ----
    t3 = time.perf_counter()
    spec_out = predict_spectrum(field_image, seg_out["mask"], crop=crop_str)
    logger.info("Spectral [%s]: MC=%.3f, LCR=%.3f, elapsed=%.1f ms",
                crop_str, spec_out["moisture_content"], spec_out["lcr"], spec_out["elapsed_ms"])

    mc  = moisture_override if moisture_override is not None else spec_out["moisture_content"]
    lcr = spec_out["lcr"]

    spec_result = SpectralResult(
        bands=[SpectralBand(**b) for b in spec_out["bands"]],
        moisture_content=mc,
        lcr=lcr,
        note=spec_out["note"],
    )

    # ---- Stage 4: Pyrolysis ----
    t4 = time.perf_counter()
    pyr_out = compute_yield(
        crop=crop_str,
        scr=seg_out["scr"],
        mc=mc,
        lcr=lcr,
        area_m2=area_m2,
        height_m=h_stubble,
        temperature_c=pyrolysis_temperature_c,
        kiln_type=kiln_type,
        residue_density_kg_m3=residue_density_kg_m3,
        carbon_price_inr_per_tco2e=carbon_price_inr_per_tco2e,
        soil_type=soil_type if soil_type in SOIL_TYPES else None,
        cut_method=None,
    )
    logger.info("Pyrolysis: yield_central=%.3f kg, N_offset=%.1f%%, P_offset=%.1f%%",
                pyr_out.biochar_yield.central, pyr_out.n_offset_pct, pyr_out.p_offset_pct)

    unc_pct = int(round(pyr_out.height_rel_uncertainty * 100))
    pyr_result = PyrolysisResult(
        volume_biomass_m3=pyr_out.volume_biomass_m3,
        dry_mass_kg=pyr_out.dry_mass_kg,
        biochar_yield=YieldRange(
            low=pyr_out.biochar_yield.low,
            central=pyr_out.biochar_yield.central,
            high=pyr_out.biochar_yield.high,
        ),
        n_offset_pct=pyr_out.n_offset_pct,
        p_offset_pct=pyr_out.p_offset_pct,
        n_offset_note="Stoichiometric crop-biochar N mass-balance + leaching-retention estimate (not a soil lab test).",
        p_offset_note="Stoichiometric citrate-soluble biochar ash-P mass-balance estimate (not a soil lab test).",
        high_cn_flag=pyr_out.high_cn_flag,
        uncertainty_note=f"Uncertainty propagated via Monte Carlo (±{unc_pct}% height, ±10% MC, ±10% LCR).",
        cut_method="default",
        height_rel_uncertainty=pyr_out.height_rel_uncertainty,
        temperature_c=pyr_out.temperature_c,
        kiln_type=pyr_out.kiln_type,
        carbon_sequestered_kg_co2e=pyr_out.carbon_sequestered_kg_co2e,
        avoided_burning_kg_co2e=pyr_out.avoided_burning_kg_co2e,
        avoided_pm25_g=pyr_out.avoided_pm25_g,
        avoided_black_carbon_g=pyr_out.avoided_black_carbon_g,
        carbon_price_inr_per_tco2e=pyr_out.carbon_price_inr_per_tco2e,
        carbon_income={
            "low": pyr_out.carbon_income.low,
            "central": pyr_out.carbon_income.central,
            "high": pyr_out.carbon_income.high,
            "unit": "INR",
            "label": "Indicative carbon income estimate",
        },
        process_emissions_kg_co2e=pyr_out.process_emissions_kg_co2e,
        soil_type=soil_type if soil_type in SOIL_TYPES else None,
        soil_dose_kg_per_acre=pyr_out.soil_dose_kg_per_acre if soil_type in SOIL_TYPES else None,
    )

    # ---- Stage 5: Advisory ----
    t5 = time.perf_counter()
    adv_out = get_advisory(
        crop=crop_str,
        scr=seg_out["scr"],
        dry_mass_kg=pyr_out.dry_mass_kg,
        biochar_yield_kg=pyr_out.biochar_yield.central,
        lcr=lcr,
        mc=mc,
        n_offset_pct=pyr_out.n_offset_pct,
        p_offset_pct=pyr_out.p_offset_pct,
        detected_crop_variety=detected_variety,
        residue_type=residue_type,
        visual_condition=visual_condition,
        is_crop_image=is_crop_image,
        carbon_sequestered_kg_co2e=pyr_out.carbon_sequestered_kg_co2e,
        avoided_burning_kg_co2e=pyr_out.avoided_burning_kg_co2e,
        avoided_pm25_g=pyr_out.avoided_pm25_g,
        temperature_c=pyrolysis_temperature_c,
        kiln_type=kiln_type,
        area_m2=area_m2,
        stubble_height_m=h_stubble,
        yield_low_kg=pyr_out.biochar_yield.low,
        yield_high_kg=pyr_out.biochar_yield.high,
        soil_type=soil_type if soil_type in SOIL_TYPES else None,
        soil_dose_kg_per_acre=pyr_out.soil_dose_kg_per_acre if soil_type in SOIL_TYPES else None,
        next_crop=next_crop,
        farmer_region=user.get("region") if user else None,
        detection_confidence=det_conf,
        language=language,
    )

    adv_result = AdvisoryResult(
        recommended_crop=adv_out.get("recommended_crop", "?"),
        crop_handling=adv_out.get("crop_handling", ""),
        pyrolysis_approach=adv_out.get("pyrolysis_approach", ""),
        soil_application=adv_out.get("soil_application", ""),
        key_risks=adv_out.get("key_risks", ""),
        reasoning=adv_out.get("reasoning", ""),
        fertilizer_plan=adv_out.get("fertilizer_plan", ""),
        soil_impact=adv_out.get("soil_impact", ""),
        caveats=adv_out.get("caveats", ""),
        ai_generated=adv_out.get("ai_generated", False),
        fallback_label=adv_out.get("fallback_label"),
        advisory_error=adv_out.get("advisory_error"),
    )

    # ---- Encode images in parallel (each is independent) ----
    warped_for_enc = cal_out.warped_image
    overlay_for_enc = seg_out["overlay"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        fut_orig    = pool.submit(_encode_b64, bgr)
        fut_warped  = pool.submit(_encode_b64, warped_for_enc) if warped_for_enc is not None else None
        fut_overlay = pool.submit(_encode_b64, overlay_for_enc)
        orig_b64    = fut_orig.result()
        warped_b64  = fut_warped.result() if fut_warped is not None else None
        overlay_b64 = fut_overlay.result()

    mode = RunMode.demo if seg_result.mode == RunMode.demo else RunMode.full

    total_ms = (time.perf_counter() - t_total) * 1e3
    logger.info("Total pipeline: %.1f ms", total_ms)

    response = AnalysisResponse(
        mode=mode,
        crop=crop_enum,
        detected_crop_variety=detected_variety,
        residue_type=residue_type,
        detection_confidence=det_conf,
        detection_source=det_source,
        is_crop_image=is_crop_image,
        visual_condition=visual_condition,
        non_crop_warning=non_crop_warning,
        area_m2=area_m2,
        stubble_height_m=h_stubble,
        calibration=cal_result,
        image_quality={
            "score": quality.score,
            "brightness": quality.brightness,
            "sharpness": quality.sharpness,
            "contrast": quality.contrast,
            "warnings": quality.warnings,
            "out_of_distribution": quality.out_of_distribution,
        },
        classification=cls_summary,
        detections=det_summary,
        segmentation=seg_result,
        spectral=spec_result,
        pyrolysis=pyr_result,
        advisory=adv_result,
        original_image_b64=orig_b64,
        warped_image_b64=warped_b64,
        mask_overlay_b64=overlay_b64,
        model_versions={
            "seg": SEG_MODEL_VERSION,
            "spectral": SPECTRAL_MODEL_VERSION,
            "regression": REGRESSION_MODEL_VERSION,
        },
        evidence=get_evidence_summary(),
        confidence_level=(
            "Low" if (not is_crop_image or quality.out_of_distribution or seg_result.mode == RunMode.demo)
            else "Medium" if quality.warnings or not cal_result.detected or det_conf < 0.65
            else "High"
        ),
        confidence_reasons=[
            *([non_crop_warning] if non_crop_warning else []),
            *quality.warnings,
            f"Crop variety auto-detected as {detected_variety} ({det_conf:.0%} confidence via {det_source}).",
            "Segmentation is a proxy/demo path." if seg_result.mode == RunMode.demo else "Segmentation checkpoint available.",
            "Reference object was not detected; scale uses manual area." if not cal_result.detected else "Reference card detected for image scale.",
        ],
        how_calculated=[
            "Residue cover is estimated from the photo; it is not a laboratory measurement.",
            "Spectral values are inferred from RGB pixels and are not spectrometer readings.",
            f"Yield uses crop density, area, residue height, moisture, temperature ({pyrolysis_temperature_c:.0f} °C), and kiln scenario ({kiln_type}).",
            "Carbon income is indicative: carbon price and screening assumptions are editable and not certified credits.",
        ],
    )
    save_analysis(response.model_dump(mode="json"), user_id=user["id"] if user else None)
    return response


@app.post("/api/report", tags=["Report"])
async def report(request: ReportRequest):
    try:
        pdf_bytes = generate_report(
            analysis=request.analysis.model_dump(),
            include_spectral=request.include_spectral_chart,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="biochar_report.pdf"'},
        )
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error("PDF generation error: %s", e)
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {e}")
