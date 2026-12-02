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
    """Tests for services/gemini_advisor.py."""

    def test_unavailable_when_no_key(self, monkeypatch):
        monkeypatch.setattr("app.config.GEMINI_API_KEY", "")
        import app.services.gemini_advisor as ga
        result = ga.get_advisory(
            crop="wheat", scr=0.5, dry_mass_kg=10.0,
            biochar_yield_kg=2.5, lcr=1.0, mc=0.2,
            n_offset_pct=15.0, p_offset_pct=8.0,
            detected_crop_variety="Wheat Straw",
        )
        assert result["ai_generated"] is False
        assert result["advisory_error"] is not None
        assert "Wheat Straw" in result["crop_handling"]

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

    def test_live_json_parsing_varies_by_crop(self, monkeypatch):
        import json
        import app.services.gemini_advisor as ga

        def _fake_gen(prompt, **kwargs):
            if "Wheat Straw" in prompt:
                payload = {
                    "recommended_crop": "chickpea",
                    "crop_handling": "Bale dry Wheat Straw carefully.",
                    "pyrolysis_approach": "Retort 500 C for Wheat Straw.",
                    "soil_application": "Pre-charge wheat char with compost.",
                    "key_risks": "Watch N lock-up for wheat residue.",
                    "reasoning": "Wheat Straw high LCR suits legume.",
                    "fertilizer_plan": "Reduce N by 15%.",
                    "soil_impact": "Boosts water retention.",
                    "caveats": "Screen only.",
                }
            else:
                payload = {
                    "recommended_crop": "lentil",
                    "crop_handling": "Sun-dry moist Rice Paddy Straw first.",
                    "pyrolysis_approach": "Slow char Rice Paddy Straw with silica control.",
                    "soil_application": "Blend rice straw biochar for paddy soil.",
                    "key_risks": "Avoid high-smoke smoldering on wet rice straw.",
                    "reasoning": "Rice Paddy Straw moisture requires drying.",
                    "fertilizer_plan": "Reduce N by 12%.",
                    "soil_impact": "Enhances silica & carbon retention.",
                    "caveats": "Screen only.",
                }
            return json.dumps(payload), "gemini-3.8-flash"

        monkeypatch.setattr(ga, "generate_gemini_content", _fake_gen)
        w = ga.get_advisory(
            crop="wheat", scr=0.6, dry_mass_kg=12.0, biochar_yield_kg=3.2,
            lcr=1.6, mc=0.14, n_offset_pct=15.0, p_offset_pct=8.0,
            detected_crop_variety="Wheat Straw",
        )
        r = ga.get_advisory(
            crop="rice", scr=0.45, dry_mass_kg=9.0, biochar_yield_kg=2.4,
            lcr=1.1, mc=0.32, n_offset_pct=12.0, p_offset_pct=6.0,
            detected_crop_variety="Rice Paddy Straw",
        )
        assert w["ai_generated"] is True
        assert r["ai_generated"] is True
        assert w["crop_handling"] != r["crop_handling"]
        assert w["recommended_crop"] != r["recommended_crop"]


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


class TestCropVisionAndSecurity:
    """Tests for services/crop_vision.py and farmer-only registration."""

    def test_auto_crop_detection_distinguishes_crops_and_flags_non_crop(self, monkeypatch):
        import json
        import app.services.crop_vision as cv_mod

        def _fake_vision(contents, **kwargs):
            # Distinguish images deterministically by encoded byte checksum in mock
            raw = contents[0].inline_data.data
            if sum(raw[:20]) % 3 == 0:
                return json.dumps({
                    "is_crop_or_residue_image": False,
                    "canonical_crop": "unknown",
                    "detected_crop_variety": "Non-Agricultural Scene",
                    "residue_type": "None",
                    "confidence": 0.92,
                    "visual_condition": "Flat uniform non-field texture.",
                    "non_crop_warning": "Uploaded image does not show agricultural crop residue.",
                }), "gemini-3.8-flash"
            return json.dumps({
                "is_crop_or_residue_image": True,
                "canonical_crop": "rice",
                "detected_crop_variety": "Rice Paddy Straw",
                "residue_type": "Scattered paddy straw",
                "confidence": 0.89,
                "visual_condition": "Dense pale golden straw with damp lower soil.",
                "non_crop_warning": None,
            }), "gemini-3.8-flash"

        monkeypatch.setattr(cv_mod, "generate_gemini_content", _fake_vision)
        img = np.random.randint(30, 220, (120, 120, 3), dtype=np.uint8)
        out = cv_mod.auto_detect_crop_and_residue(img)
        assert "detected_crop_variety" in out
        assert out["crop"] in (cv_mod.CropType.rice, cv_mod.CropType.unknown)
        assert 0.0 <= out["detection_confidence"] <= 1.0

        # Check offline flat texture heuristic flags non-crop when vision unavailable
        def _fail_vision(*args, **kwargs):
            raise cv_mod.GeminiUnavailableError("offline")

        monkeypatch.setattr(cv_mod, "generate_gemini_content", _fail_vision)
        flat = np.full((100, 100, 3), 180, dtype=np.uint8)
        flat_out = cv_mod.auto_detect_crop_and_residue(flat)
        assert flat_out["is_crop_image"] is False
        assert flat_out["non_crop_warning"] is not None

    def test_economics_unmounted_and_farmer_role_and_admin_management(self):
        from app.main import app
        from app.db.database import SessionLocal
        from app.routers.auth import RegisterRequest, register, initialize_users_table, ensure_admin_seed
        from app.routers.admin import (
            AdminFarmerCreateRequest,
            AdminFarmerUpdateRequest,
            AdminLoginRequest,
            admin_login,
            create_farmer_by_admin,
            delete_farmer_by_admin,
            list_farmers,
            update_farmer_by_admin,
        )

        initialize_users_table()
        ensure_admin_seed()
        route_paths = set(app.openapi()["paths"].keys())
        assert "/api/economics" not in route_paths
        assert "/api/analyze" in route_paths
        assert "/api/chat" in route_paths
        assert "/api/admin/login" in route_paths
        assert "/api/admin/farmers" in route_paths

        # Drive async coroutines cleanly without asyncio.ProactorEventLoop socketpair
        import uuid
        def _run_sync(coro):
            try:
                coro.send(None)
            except StopIteration as stop:
                return stop.value
            raise RuntimeError("Unexpected pending awaitable")

        spoof_email = f"farmer_check_{uuid.uuid4().hex[:8]}@example.com"
        spoof_res = _run_sync(
            register(
                RegisterRequest(
                    email=spoof_email,
                    password="password123",
                    name="Field Operator",
                    region="Punjab",
                    role="admin",
                )
            )
        )
        assert spoof_res["user"]["role"] == "farmer"
        assert spoof_res["user"]["region"] == "Punjab"

        with SessionLocal() as db:
            # Verify creating a second admin is blocked
            import pytest
            from fastapi import HTTPException
            from app.routers.auth import create_user
            with pytest.raises(HTTPException) as exc_info:
                create_user(f"second_admin_{uuid.uuid4().hex[:6]}@example.com", "secret123", "Second Admin", "admin")
            assert exc_info.value.status_code == 403

            adm_res = _run_sync(
                admin_login(AdminLoginRequest(email="admin@agribiochar.local", password="Admin@12345"), db=db)
            )
            assert adm_res["user"]["role"] == "admin"
            admin_user = adm_res["user"]

            # Clean up synthetic farmer_check user via admin delete
            assert delete_farmer_by_admin(spoof_res["user"]["id"], admin_user=admin_user, db=db)["status"] == "deleted"

            f_email = f"managed_{uuid.uuid4().hex[:8]}@example.com"
            created = create_farmer_by_admin(
                AdminFarmerCreateRequest(
                    name="Managed Farmer",
                    email=f_email,
                    password="secret123",
                    region="Karnataka",
                    preferred_crop="Paddy Straw",
                ),
                admin_user=admin_user,
                db=db,
            )
            fid = created["farmer"]["id"]
            listed = list_farmers(search=f_email, status="all", region=None, role="farmer", admin_user=admin_user, db=db)
            assert any(f["id"] == fid for f in listed["farmers"])

            updated = update_farmer_by_admin(
                fid,
                AdminFarmerUpdateRequest(name="Updated Farmer", is_active=False),
                admin_user=admin_user,
                db=db,
            )
            assert updated["farmer"]["name"] == "Updated Farmer"
            assert updated["farmer"]["is_active"] is False

            deleted = delete_farmer_by_admin(fid, admin_user=admin_user, db=db)
            assert deleted["status"] == "deleted"

    def test_persistent_storage_pragmas_duplicate_409_and_admin_settings(self):
        import uuid
        import pytest
        from fastapi import HTTPException
        from sqlalchemy import text
        from app.db.database import DATABASE_URL, SessionLocal, init_db
        from app.db.models import AnalysisRecord
        from app.routers.auth import RegisterRequest, register, seed_admin_if_missing
        from app.routers.admin import (
            AdminFarmerCreateRequest,
            AdminLoginRequest,
            AdminSettingsUpdateRequest,
            admin_login,
            admin_stats,
            create_user_by_admin,
            delete_user_by_admin,
            get_admin_settings,
            list_admin_analyses,
            list_users_admin,
            update_admin_settings,
        )
        from app.services.analysis_log import list_analyses, save_analysis

        init_db()
        seed_admin_if_missing()

        def _run_sync(coro):
            try:
                coro.send(None)
            except StopIteration as stop:
                return stop.value
            raise RuntimeError("Unexpected pending awaitable")

        with SessionLocal() as db:
            if DATABASE_URL.startswith("sqlite"):
                jmode = str(db.execute(text("PRAGMA journal_mode;")).scalar() or "").lower()
                fk = int(db.execute(text("PRAGMA foreign_keys;")).scalar() or 0)
                assert jmode == "wal"
                assert fk == 1

        email = f"persist_{uuid.uuid4().hex[:8]}@example.com"
        reg_res = _run_sync(
            register(
                RegisterRequest(
                    email=email,
                    password="password123",
                    name="Persistent Farmer",
                    phone="+919900112233",
                    region="Telangana",
                )
            )
        )
        farmer_id = int(reg_res["user"]["id"])
        assert farmer_id > 0
        assert reg_res["user"]["phone"] == "+919900112233"

        with pytest.raises(HTTPException) as dup_exc:
            _run_sync(
                register(
                    RegisterRequest(
                        email=email.upper(),
                        password="password123",
                        name="Duplicate Farmer",
                        region="Telangana",
                    )
                )
            )
        assert dup_exc.value.status_code == 409

        analysis_id = save_analysis(
            {
                "crop": "rice_straw",
                "detected_crop_variety": "Rice Straw (Oryza sativa)",
                "area_m2": 250.0,
                "stubble_height_m": 0.2,
                "spectral": {"moisture_content": 0.14, "lcr": 1.25},
                "segmentation": {"scr": 0.62},
                "pyrolysis": {
                    "dry_mass_kg": 420.0,
                    "biochar_yield": {"central": 145.0},
                    "n_offset_pct": 12.0,
                    "p_offset_pct": 18.0,
                    "high_cn_flag": False,
                },
                "mode": "calibration_card",
            },
            user_id=farmer_id,
        )
        scoped_rows = list_analyses(limit=20, user_id=farmer_id)
        assert any(r["id"] == analysis_id and r["user_id"] == farmer_id for r in scoped_rows)

        with SessionLocal() as db:
            adm_res = _run_sync(
                admin_login(AdminLoginRequest(email="admin@agribiochar.local", password="Admin@12345"), db=db)
            )
            admin_user = adm_res["user"]
            users_payload = list_users_admin(search=email, status="all", region=None, role="farmer", admin_user=admin_user, db=db)
            assert len(users_payload["users"]) == 1
            assert users_payload["users"][0]["analyses_count"] >= 1

            analyses_payload = list_admin_analyses(limit=20, admin_user=admin_user, db=db)
            assert any(a["id"] == analysis_id and a["user_id"] == farmer_id for a in analyses_payload["analyses"])

            stats_payload = admin_stats(admin_user=admin_user, db=db)
            assert stats_payload["counts"]["analyses"] >= 1

            orig = get_admin_settings(admin_user=admin_user, db=db)["settings"].get("default_carbon_price_inr", "1200")
            upd_set = update_admin_settings(
                AdminSettingsUpdateRequest(settings={"default_carbon_price_inr": "1550"}),
                admin_user=admin_user,
                db=db,
            )
            assert upd_set["settings"]["default_carbon_price_inr"] == "1550"

            # Verify fresh SessionLocal reads the persisted setting and farmer
            with SessionLocal() as fresh_db:
                re_read = get_admin_settings(admin_user=admin_user, db=fresh_db)
                assert re_read["settings"]["default_carbon_price_inr"] == "1550"
            update_admin_settings(
                AdminSettingsUpdateRequest(settings={"default_carbon_price_inr": orig}),
                admin_user=admin_user,
                db=db,
            )

            # Create & delete another farmer cleanly and remove temp analysis record
            adm_created = create_user_by_admin(
                AdminFarmerCreateRequest(
                    name="Admin Created",
                    email=f"adm_{uuid.uuid4().hex[:8]}@example.com",
                    password="password123",
                    region="Bihar",
                ),
                admin_user=admin_user,
                db=db,
            )
            assert adm_created["status"] == "created"
            assert delete_user_by_admin(adm_created["user"]["id"], admin_user=admin_user, db=db)["status"] == "deleted"
            assert delete_user_by_admin(farmer_id, admin_user=admin_user, db=db)["status"] == "deleted"
            temp_log = db.query(AnalysisRecord).filter(AnalysisRecord.id == analysis_id).first()
            if temp_log:
                db.delete(temp_log)
                db.commit()
