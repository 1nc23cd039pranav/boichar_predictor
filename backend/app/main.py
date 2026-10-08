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
import time
from contextlib import asynccontextmanager
from typing import Optional

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, JSONResponse

from app.config import (
    DEFAULT_AREA_M2, DEFAULT_HEIGHT_M, HEIGHT_DEFAULTS,
    SEG_MODEL_VERSION, SPECTRAL_MODEL_VERSION, REGRESSION_MODEL_VERSION,
    GEMINI_MODEL,
)
from app.schemas import (
    AnalysisResponse, CalibrationResult, CropType, HealthResponse,
    ModelInfoResponse, PyrolysisResult, ReportRequest, RunMode,
    SegmentationResult, SpectralBand, SpectralResult, YieldRange, AdvisoryResult,
)
from app.services.calibration  import detect_and_calibrate
from app.services.segmentation  import segment_field
from app.services.spectral_gan  import predict_spectrum
from app.services.pyrolysis     import compute_yield
from app.services.gemini_advisor import get_advisory
from app.services.report        import generate_report
from app.services.evidence     import get_evidence_summary

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("main")

MAX_UPLOAD_BYTES  = 20 * 1024 * 1024   # 20 MB
ALLOWED_TYPES     = {"image/jpeg", "image/png", "image/jpg"}
ALLOWED_EXTENSION = {".jpg", ".jpeg", ".png"}


# ---------------------------------------------------------------------------
# Lifespan (model loading)
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up – loading models (if available)…")
    # Models are loaded lazily inside service modules; nothing to do here yet.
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                   "http://localhost:5180", "http://127.0.0.1:5180",
                   "http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _decode_image(raw: bytes) -> np.ndarray:
    arr = np.frombuffer(raw, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None:
        raise HTTPException(status_code=422, detail="Could not decode image. Send a valid JPEG or PNG.")
    return bgr


def _encode_b64(bgr: np.ndarray, fmt: str = ".jpg") -> str:
    ok, buf = cv2.imencode(fmt, bgr, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        return ""
    return base64.b64encode(buf.tobytes()).decode("utf-8")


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


@app.post("/api/analyze", response_model=AnalysisResponse, tags=["Analysis"])
async def analyze(
    image:          UploadFile = File(..., description="Field photograph (JPEG/PNG, max 20 MB)"),
    crop:           CropType   = Form(...),
    area_m2:        float      = Form(default=DEFAULT_AREA_M2, ge=0.01, le=10000.0),
    stubble_height: Optional[float] = Form(default=None, ge=0.01, le=5.0),
    moisture_override: Optional[float] = Form(default=None, ge=0.0, lt=1.0),
):
    t_total = time.perf_counter()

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
    crop_str = crop.value
    h_stubble = stubble_height or HEIGHT_DEFAULTS.get(crop_str, DEFAULT_HEIGHT_M)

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

    # ---- Stage 3: Spectral reconstruction ----
    t3 = time.perf_counter()
    spec_out = predict_spectrum(field_image, seg_out["mask"])
    logger.info("Spectral: MC=%.3f, LCR=%.3f, elapsed=%.1f ms",
                spec_out["moisture_content"], spec_out["lcr"], spec_out["elapsed_ms"])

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
    )
    logger.info("Pyrolysis: yield_central=%.3f kg, N_offset=%.1f%%, P_offset=%.1f%%",
                pyr_out.biochar_yield.central, pyr_out.n_offset_pct, pyr_out.p_offset_pct)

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
        high_cn_flag=pyr_out.high_cn_flag,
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
    )

    adv_result = AdvisoryResult(
        recommended_crop=adv_out.get("recommended_crop", "?"),
        reasoning=adv_out.get("reasoning", ""),
        fertilizer_plan=adv_out.get("fertilizer_plan", ""),
        soil_impact=adv_out.get("soil_impact", ""),
        caveats=adv_out.get("caveats", ""),
        ai_generated=adv_out.get("ai_generated", False),
        fallback_label=adv_out.get("fallback_label"),
    )

    # ---- Encode images ----
    orig_b64    = _encode_b64(bgr)
    warped_b64  = _encode_b64(cal_out.warped_image) if cal_out.warped_image is not None else None
    overlay_b64 = _encode_b64(seg_out["overlay"])

    mode = RunMode.demo if seg_result.mode == RunMode.demo else RunMode.full

    total_ms = (time.perf_counter() - t_total) * 1e3
    logger.info("Total pipeline: %.1f ms", total_ms)

    return AnalysisResponse(
        mode=mode,
        crop=crop,
        area_m2=area_m2,
        stubble_height_m=h_stubble,
        calibration=cal_result,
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
    )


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
