"""
Tests for the backend services.
Run with: pytest tests/ -v

All tests use synthetic data; no external resources are required.
"""
from __future__ import annotations

import math
import numpy as np
import pytest


# ---------------------------------------------------------------------------
# Calibration tests
# ---------------------------------------------------------------------------

class TestCalibration:
    """Tests for services/calibration.py."""

    def _make_card_image(self, card_w_px: int = 200, card_h_px: int = 126,
                         noise: bool = False) -> np.ndarray:
        """Create a synthetic white rectangle on a dark background."""
        import cv2
        img = np.zeros((400, 600, 3), dtype=np.uint8)
        img[100:100+card_h_px, 150:150+card_w_px] = 220   # white card
        # Draw a visible rectangle border
        cv2.rectangle(img, (150, 100), (150+card_w_px, 100+card_h_px), (0, 0, 0), 2)
        if noise:
            rng = np.random.default_rng(0)
            img = np.clip(img.astype(int) + rng.integers(-20, 20, img.shape), 0, 255).astype(np.uint8)
        return img

    def test_no_card_returns_failure(self):
        """Blank image should return detected=False with a useful message."""
        from app.services.calibration import detect_and_calibrate
        blank = np.zeros((480, 640, 3), dtype=np.uint8)
        result = detect_and_calibrate(blank)
        assert result.detected is False
        assert len(result.failure_reason) > 10

    def test_invalid_image_returns_failure(self):
        """Non-image array should return detected=False."""
        from app.services.calibration import detect_and_calibrate
        bad = np.zeros((10,), dtype=np.uint8)
        result = detect_and_calibrate(bad)
        assert result.detected is False

    def test_gray_world_runs(self):
        """Gray-world normalization should not crash."""
        from app.services.calibration import _gray_world
        img = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        out = _gray_world(img)
        assert out.shape == img.shape
        assert out.dtype == np.uint8

    def test_order_corners_consistent(self):
        """Corner ordering should be deterministic and correct."""
        from app.services.calibration import _order_corners
        pts = np.array([[100, 50], [200, 50], [200, 150], [100, 150]], dtype=np.float32)
        ordered = _order_corners(pts)
        # top-left should have smallest sum of coords
        assert ordered[0][0] < ordered[1][0]   # tl.x < tr.x
        assert ordered[0][1] < ordered[3][1]   # tl.y < bl.y


# ---------------------------------------------------------------------------
# Pyrolysis tests
# ---------------------------------------------------------------------------

class TestPyrolysis:
    """Tests for services/pyrolysis.py using hand-computed values."""

    def test_zero_scr_gives_zero_yield(self):
        from app.services.pyrolysis import compute_yield
        result = compute_yield(crop="wheat", scr=0.0, mc=0.3, lcr=1.2)
        assert result.biochar_yield.central == pytest.approx(0.0, abs=1e-9)
        assert result.dry_mass_kg == pytest.approx(0.0, abs=1e-9)

    def test_wheat_hand_calculation(self):
        """Verify against hand-computed values for wheat."""
        from app.services.pyrolysis import compute_yield
        from app.config import ALPHA, BETA, BULK_DENSITY, HEIGHT_DEFAULTS, DEFAULT_AREA_M2
        scr, mc, lcr = 0.5, 0.20, 1.0
        crop = "wheat"
        h = HEIGHT_DEFAULTS[crop]
        rho = BULK_DENSITY[crop]
        v   = DEFAULT_AREA_M2 * scr * h
        m   = v * rho * (1 - mc)
        y   = m * (ALPHA * lcr + BETA * (1 - mc))

        result = compute_yield(crop=crop, scr=scr, mc=mc, lcr=lcr)
        assert result.biochar_yield.central == pytest.approx(y, rel=1e-6)
        assert result.dry_mass_kg == pytest.approx(m, rel=1e-6)

    def test_impact_outputs_scale_with_price_and_density(self):
        from app.services.pyrolysis import compute_yield
        base = compute_yield("wheat", scr=0.5, mc=0.2, lcr=1.0, carbon_price_inr_per_tco2e=1000)
        priced = compute_yield("wheat", scr=0.5, mc=0.2, lcr=1.0, carbon_price_inr_per_tco2e=2000)
        dense = compute_yield("wheat", scr=0.5, mc=0.2, lcr=1.0, residue_density_kg_m3=400)
        assert priced.carbon_income.central == pytest.approx(base.carbon_income.central * 2)
        assert dense.dry_mass_kg > base.dry_mass_kg
        assert base.avoided_pm25_g > 0
        assert base.avoided_black_carbon_g > 0

    def test_invalid_scr_raises(self):
        from app.services.pyrolysis import compute_yield
        with pytest.raises(ValueError, match="SCR"):
            compute_yield(crop="wheat", scr=1.5, mc=0.3, lcr=1.0)

    def test_invalid_mc_raises(self):
        from app.services.pyrolysis import compute_yield
        with pytest.raises(ValueError, match="MC"):
            compute_yield(crop="wheat", scr=0.5, mc=1.0, lcr=1.0)

    def test_unknown_crop_raises(self):
        from app.services.pyrolysis import compute_yield
        with pytest.raises(ValueError, match="Unknown crop"):
            compute_yield(crop="corn", scr=0.5, mc=0.3, lcr=1.0)

    def test_high_cn_flag_above_threshold(self):
        from app.services.pyrolysis import compute_yield
        from app.config import LCR_THRESHOLD
        result = compute_yield(crop="rice", scr=0.5, mc=0.3, lcr=LCR_THRESHOLD + 0.1)
        assert result.high_cn_flag is True

    def test_high_cn_flag_below_threshold(self):
        from app.services.pyrolysis import compute_yield
        from app.config import LCR_THRESHOLD
        result = compute_yield(crop="rice", scr=0.5, mc=0.3, lcr=LCR_THRESHOLD - 0.1)
        assert result.high_cn_flag is False

    def test_yield_monotone_in_scr(self):
        """Higher SCR should yield more biochar, everything else equal."""
        from app.services.pyrolysis import compute_yield
        y1 = compute_yield(crop="maize", scr=0.3, mc=0.25, lcr=1.0).biochar_yield.central
        y2 = compute_yield(crop="maize", scr=0.6, mc=0.25, lcr=1.0).biochar_yield.central
        assert y2 > y1

    def test_uncertainty_range_ordered(self):
        """low <= central <= high."""
        from app.services.pyrolysis import compute_yield
        result = compute_yield(crop="wheat", scr=0.5, mc=0.3, lcr=1.2)
        yr = result.biochar_yield
        assert yr.low <= yr.central <= yr.high

    def test_n_offset_capped(self):
        from app.services.pyrolysis import compute_yield
        from app.config import N_OFFSET_CAP_PCT
        # Very large yield to push offset past cap
        result = compute_yield(crop="wheat", scr=1.0, mc=0.01, lcr=3.0,
                               area_m2=10000.0, height_m=2.0)
        assert result.n_offset_pct <= N_OFFSET_CAP_PCT

    def test_p_offset_capped(self):
        from app.services.pyrolysis import compute_yield
        from app.config import P_OFFSET_CAP_PCT
        result = compute_yield(crop="wheat", scr=1.0, mc=0.01, lcr=3.0,
                               area_m2=10000.0, height_m=2.0)
        assert result.p_offset_pct <= P_OFFSET_CAP_PCT

    def test_stoichiometric_crop_specific_offsets(self):
        from app.services.pyrolysis import compute_yield
        rice = compute_yield(crop="rice", scr=0.4, mc=0.2, lcr=1.1, area_m2=10.0, height_m=0.10)
        husk = compute_yield(crop="rice_husk", scr=0.4, mc=0.2, lcr=1.1, area_m2=10.0, height_m=0.10)
        assert rice.n_offset_pct > 0 and rice.p_offset_pct > 0
        # Rice straw has higher residual N/P mass fraction than rice husk at equal yield
        assert rice.n_offset_pct != husk.n_offset_pct

    def test_harvest_cut_method_reduces_uncertainty(self):
        from app.services.pyrolysis import compute_yield
        uncal = compute_yield(crop="wheat", scr=0.5, mc=0.2, lcr=1.1, height_m=0.08, cut_method="default")
        measured = compute_yield(crop="wheat", scr=0.5, mc=0.2, lcr=1.1, height_m=0.08, cut_method="field_measured")
        assert uncal.height_rel_uncertainty == pytest.approx(0.20)
        assert measured.height_rel_uncertainty == pytest.approx(0.05)
        assert (measured.biochar_yield.high - measured.biochar_yield.low) < (uncal.biochar_yield.high - uncal.biochar_yield.low)

    def test_cubic_spline_water_interpolation_bounds(self):
        from app.services.spectral_gan import _estimate_mc_lcr
        spec = np.linspace(0.05, 0.85, 31)
        mc, lcr = _estimate_mc_lcr(spec)
        assert 0.05 <= mc <= 0.80
        assert 0.3 <= lcr <= 3.0


# ---------------------------------------------------------------------------
# Gemini advisory tests (mocked)
# ---------------------------------------------------------------------------

class TestGeminiAdvisory:
    """Tests for services/gemini_advisor.py using mock clients."""

    def test_fallback_when_no_key(self, monkeypatch):
        monkeypatch.setattr("app.config.GEMINI_API_KEY", "")
        # Re-import to pick up patched value
        import importlib
        import app.services.gemini_advisor as ga
        importlib.reload(ga)
        result = ga.get_advisory(
            crop="wheat", scr=0.5, dry_mass_kg=10.0,
            biochar_yield_kg=2.5, lcr=1.0, mc=0.2,
            n_offset_pct=15.0, p_offset_pct=8.0
        )
        assert result["ai_generated"] is False
        assert "fallback_label" in result

    def test_lcr_above_threshold_sets_flag(self):
        from app.services.gemini_advisor import _apply_legume_rule
        from app.config import LCR_THRESHOLD
        flag, instruction = _apply_legume_rule(LCR_THRESHOLD + 0.1)
        assert flag is True
        assert "legume" in instruction.lower()

    def test_lcr_below_threshold_no_flag(self):
        from app.services.gemini_advisor import _apply_legume_rule
        from app.config import LCR_THRESHOLD
        flag, instruction = _apply_legume_rule(LCR_THRESHOLD - 0.1)
        assert flag is False
        assert instruction == ""

    def test_fallback_advisory_structure(self):
        from app.services.gemini_advisor import _fallback_advisory
        result = _fallback_advisory(
            crop="rice", scr=0.4, dry_mass_kg=8.0, biochar_yield_kg=2.0,
            lcr=1.0, mc=0.25, n_offset_pct=12.0, p_offset_pct=6.0,
            high_cn_flag=False, reason="test",
        )
        for key in ["recommended_crop", "reasoning", "fertilizer_plan", "soil_impact", "caveats"]:
            assert key in result
        assert result["ai_generated"] is False

    def test_fallback_with_high_cn(self):
        from app.services.gemini_advisor import _fallback_advisory
        result = _fallback_advisory(
            crop="wheat", scr=0.6, dry_mass_kg=12.0, biochar_yield_kg=3.0,
            lcr=1.6, mc=0.2, n_offset_pct=20.0, p_offset_pct=10.0,
            high_cn_flag=True, reason="test",
        )
        # Should recommend a legume
        assert result["recommended_crop"] in ("chickpea", "soybean")


# ---------------------------------------------------------------------------
# Spectral tests
# ---------------------------------------------------------------------------

class TestSpectral:
    """Tests for services/spectral_gan.py."""

    def test_predict_spectrum_shape(self):
        from app.services.spectral_gan import predict_spectrum
        from app.config import BAND_LIST_NM
        img  = np.random.randint(50, 200, (100, 100, 3), dtype=np.uint8)
        mask = np.ones((100, 100), dtype=np.uint8) * 255
        result = predict_spectrum(img, mask)
        assert len(result["bands"]) == len(BAND_LIST_NM)
        assert 0.0 <= result["moisture_content"] < 1.0
        assert result["lcr"] > 0.0

    def test_empty_mask_returns_defaults(self):
        from app.services.spectral_gan import predict_spectrum
        img  = np.zeros((100, 100, 3), dtype=np.uint8)
        mask = np.zeros((100, 100), dtype=np.uint8)
        result = predict_spectrum(img, mask)
        assert len(result["bands"]) == 31


# ---------------------------------------------------------------------------
# Segmentation tests
# ---------------------------------------------------------------------------

class TestSegmentation:
    """Tests for services/segmentation.py."""

    def test_demo_mode_returns_mask(self):
        from app.services.segmentation import segment_field
        img = np.random.randint(0, 255, (200, 200, 3), dtype=np.uint8)
        result = segment_field(img)
        assert "mask" in result
        assert "scr" in result
        assert 0.0 <= result["scr"] <= 1.0
        assert result["mask"].shape == (200, 200)

    def test_scr_all_residue(self):
        """A fully yellow-tan image should yield high SCR."""
        from app.services.segmentation import segment_field
        # HSV: hue~20 (tan), sat~100, val~180 → residue
        img_hsv = np.zeros((100, 100, 3), dtype=np.uint8)
        img_hsv[:, :] = [20, 100, 180]   # HSV
        import cv2
        img_bgr = cv2.cvtColor(img_hsv, cv2.COLOR_HSV2BGR)
        result = segment_field(img_bgr)
        assert result["scr"] > 0.3   # should detect substantial residue


# ---------------------------------------------------------------------------
# Schema validation tests
# ---------------------------------------------------------------------------

class TestSchemas:
    """Basic Pydantic model validation tests."""

    def test_analysis_response_instantiation(self):
        from app.schemas import (
            AnalysisResponse, CalibrationResult, CropType, RunMode,
            SegmentationResult, SpectralBand, SpectralResult,
            PyrolysisResult, YieldRange, AdvisoryResult
        )
        from app.config import BAND_LIST_NM
        # Build a minimal valid response
        ar = AnalysisResponse(
            mode=RunMode.demo,
            crop=CropType.wheat,
            area_m2=1.0,
            stubble_height_m=0.08,
            calibration=CalibrationResult(pixels_per_cm=23.4, detected=True, confidence=0.9),
            segmentation=SegmentationResult(scr=0.45, model_used="test", mode=RunMode.demo),
            spectral=SpectralResult(
                bands=[SpectralBand(wavelength_nm=wl, reflectance=0.3) for wl in BAND_LIST_NM],
                moisture_content=0.25,
                lcr=1.1,
            ),
            pyrolysis=PyrolysisResult(
                volume_biomass_m3=0.0036,
                dry_mass_kg=0.166,
                biochar_yield=YieldRange(low=0.05, central=0.07, high=0.09),
                n_offset_pct=10.5,
                p_offset_pct=5.6,
                high_cn_flag=False,
            ),
            advisory=AdvisoryResult(
                recommended_crop="wheat",
                reasoning="Test reasoning.",
                fertilizer_plan="Test plan.",
                soil_impact="Test impact.",
                caveats="Test caveats.",
                ai_generated=False,
            ),
        )
        assert ar.mode == RunMode.demo
        assert ar.crop == CropType.wheat
