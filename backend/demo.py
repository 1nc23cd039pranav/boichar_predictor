"""
demo.py - End-to-end pipeline demonstration script using real backend services.

Runs:
  1. Calibration & Homography Rectification
  2. Residue Semantic Segmentation & SCR
  3. Spectral Reconstruction (31 bands, R680, MC, LCR)
  4. Pyrolysis Yield Estimation & Monte Carlo Uncertainty
  5. Agronomic Rotation Advisory (with C:N Safety Guard)
  6. Compiles and saves a sample PDF report (demo_report.pdf)
"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app.schemas import (
    AnalysisResponse, CalibrationResult, CropType, PyrolysisResult,
    RunMode, SegmentationResult, SpectralBand, SpectralResult, YieldRange, AdvisoryResult
)
from app.services.calibration import detect_and_calibrate
from app.services.segmentation import segment_field
from app.services.spectral_gan import predict_spectrum
from app.services.pyrolysis import compute_yield
from app.services.gemini_advisor import get_advisory
from app.services.report import generate_report


def run_demo():
    print("=" * 70)
    print(" Agri-Residue Biochar & Crop Management Platform — End-to-End Demo")
    print("=" * 70)

    # 1. Load or synthesize a test field image
    synth_img_path = ROOT / "data" / "synthetic" / "quad_0001.jpg"
    if not synth_img_path.exists():
        synth_img_path = ROOT.parent / "data" / "synthetic" / "quad_0001.jpg"
    if synth_img_path.exists():
        print(f"\n[1/6] Loading field quadrant image from: {synth_img_path.name}")
        bgr = cv2.imread(str(synth_img_path))
    else:
        print("\n[1/6] Synthesizing 640x480 quadrant field image...")
        bgr = np.full((480, 640, 3), (45, 60, 85), dtype=np.uint8)
        cv2.rectangle(bgr, (240, 180), (380, 270), (245, 245, 245), -1)

    # 2. Calibration
    print("\n[2/6] Running Stage 1: Geometric & Color Calibration...")
    t0 = time.perf_counter()
    cal_out = detect_and_calibrate(bgr)
    t_cal = (time.perf_counter() - t0) * 1e3
    print(f"      Card Detected: {cal_out.detected}")
    print(f"      Linear Scale:  {cal_out.pixels_per_cm:.2f} px/cm")
    print(f"      Elapsed Time:  {t_cal:.1f} ms")

    field_image = cal_out.warped_image if cal_out.detected and cal_out.warped_image is not None else bgr

    # 3. Segmentation
    print("\n[3/6] Running Stage 2: Residue Segmentation...")
    t0 = time.perf_counter()
    seg_out = segment_field(field_image)
    t_seg = (time.perf_counter() - t0) * 1e3
    scr = seg_out["scr"]
    print(f"      Surface Cover Ratio (SCR): {scr:.1%}")
    print(f"      Segmentation Model:       {seg_out['model_used']}")
    print(f"      Elapsed Time:             {t_seg:.1f} ms")

    # 4. Spectral Reconstruction
    print("\n[4/6] Running Stage 3: Hyperspectral Reconstruction (31 bands)...")
    t0 = time.perf_counter()
    spec_out = predict_spectrum(field_image, seg_out["mask"])
    t_spec = (time.perf_counter() - t0) * 1e3
    mc = spec_out["moisture_content"]
    lcr = spec_out["lcr"]
    print(f"      Reconstructed Bands:      {len(spec_out['bands'])} bands (400-1000 nm)")
    print(f"      Estimated Moisture (MC):  {mc:.1%}")
    print(f"      Estimated LCR (Lignin):   {lcr:.3f}")
    print(f"      Elapsed Time:             {t_spec:.1f} ms")

    # 5. Pyrolysis Stoichiometry & Uncertainty
    print("\n[5/6] Running Stage 4: Biochar Pyrolysis Stoichiometry...")
    crop = "wheat"
    area_m2 = 1000.0  # 1,000 m² field
    height_m = 0.08
    pyro_out = compute_yield(crop=crop, scr=scr, mc=mc, lcr=lcr, area_m2=area_m2, height_m=height_m)
    y_low = pyro_out.biochar_yield.low
    y_mid = pyro_out.biochar_yield.central
    y_high = pyro_out.biochar_yield.high
    print(f"      Crop:                     {crop}")
    print(f"      Field Area:               {area_m2:.1f} m²")
    print(f"      Dry Biomass Mass:         {pyro_out.dry_mass_kg:.1f} kg")
    print(f"      Biochar Yield (P10):      {y_low:.1f} kg [Low estimate]")
    print(f"      Biochar Yield (P50):      {y_mid:.1f} kg [Central estimate]")
    print(f"      Biochar Yield (P90):      {y_high:.1f} kg [High estimate]")
    print(f"      Nitrogen (N) Offset:      {pyro_out.n_offset_pct:.1f}% (Illustrative)")
    print(f"      Phosphorus (P) Offset:    {pyro_out.p_offset_pct:.1f}% (Illustrative)")
    print(f"      High C:N Ratio Flag:      {pyro_out.high_cn_flag} (LCR threshold 1.4)")

    # 6. Agronomic Advisory
    print("\n[6/6] Running Stage 5: Agronomic Rotation Advisory...")
    adv_out = get_advisory(
        crop=crop,
        scr=scr,
        dry_mass_kg=pyro_out.dry_mass_kg,
        biochar_yield_kg=y_mid,
        lcr=lcr,
        mc=mc,
        n_offset_pct=pyro_out.n_offset_pct,
        p_offset_pct=pyro_out.p_offset_pct,
    )
    print(f"      Recommended Crop:         {adv_out['recommended_crop']}")
    print(f"      Advisory Mode:            {'AI Generated' if not adv_out.get('is_fallback') else 'Fallback Rule-Based'}")
    print(f"      Reasoning Summary:        {adv_out['reasoning'][:120]}...")

    # 7. Generate PDF Report
    print("\n[+] Compiling PDF Agronomic Report...")
    analysis_resp = AnalysisResponse(
        mode=RunMode.demo,
        crop=CropType.wheat,
        area_m2=area_m2,
        stubble_height_m=height_m,
        calibration=CalibrationResult(
            pixels_per_cm=cal_out.pixels_per_cm if cal_out.detected else 0.0,
            detected=cal_out.detected,
            confidence=cal_out.confidence,
            failure_reason=cal_out.failure_reason or None,
            illumination_method=cal_out.illumination_method,
        ),
        segmentation=SegmentationResult(
            scr=scr,
            model_used=seg_out["model_used"],
            mode=seg_out["mode"],
            elapsed_ms=t_seg,
        ),
        spectral=SpectralResult(
            bands=[SpectralBand(**b) for b in spec_out["bands"]],
            moisture_content=mc,
            lcr=lcr,
            mode=spec_out["mode"],
            note=spec_out["note"],
            elapsed_ms=t_spec,
        ),
        pyrolysis=PyrolysisResult(
            volume_biomass_m3=pyro_out.volume_biomass_m3,
            dry_mass_kg=pyro_out.dry_mass_kg,
            biochar_yield=YieldRange(low=y_low, central=y_mid, high=y_high),
            n_offset_pct=pyro_out.n_offset_pct,
            p_offset_pct=pyro_out.p_offset_pct,
            high_cn_flag=pyro_out.high_cn_flag,
        ),
        advisory=AdvisoryResult(**adv_out),
    )

    pdf_bytes = generate_report(analysis_resp.model_dump(), include_spectral=True)
    pdf_out_path = ROOT.parent / "demo_report.pdf"
    with open(pdf_out_path, "wb") as f:
        f.write(pdf_bytes)

    print(f"[OK] Demo PDF Report saved to: {pdf_out_path} ({len(pdf_bytes):,} bytes)")
    print("\n" + "=" * 70)
    print(" DEMO COMPLETED SUCCESSFULLY — ALL PIPELINE STAGES OPERATIONAL")
    print("=" * 70)


if __name__ == "__main__":
    run_demo()
