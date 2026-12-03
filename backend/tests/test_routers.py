"""
test_routers.py - Tests for auth (farmer-only registration), biomass, carbon, dashboard, chat, and extended crop types.
"""
from __future__ import annotations

import io
import uuid

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

client = TestClient(app)


def test_auth_register_login_me_and_change_password():
    email = f"farmer_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "secret123", "name": "Test Farmer", "phone": "+919876543210", "role": "farmer"},
    )
    assert reg.status_code == 201
    reg_body = reg.json()
    assert reg_body["user"]["email"] == email
    assert reg_body["user"]["phone"] == "+919876543210"
    assert "access_token" in reg_body

    # Duplicate registration fails cleanly with 409 Conflict
    dup = client.post(
        "/api/auth/register",
        json={"email": email, "password": "secret123", "name": "Test Farmer"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post("/api/auth/login-json", json={"email": email, "password": "wrong"})
    assert bad_login.status_code == 401

    # Login JSON succeeds
    login_ok = client.post("/api/auth/login-json", json={"email": email, "password": "secret123"})
    assert login_ok.status_code == 200
    token = login_ok.json()["access_token"]

    # Me requires auth and returns profile
    assert client.get("/api/auth/me").status_code == 401
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == email

    # Password update succeeds
    chg = client.post(
        "/api/auth/change-password",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "secret123", "new_password": "newsecret456"},
    )
    assert chg.status_code == 200

    # Old password fails; new password works
    assert client.post("/api/auth/login-json", json={"email": email, "password": "secret123"}).status_code == 401
    assert client.post("/api/auth/login-json", json={"email": email, "password": "newsecret456"}).status_code == 200


def test_biomass_estimation_and_uncertainty_order():
    res = client.post(
        "/api/biomass",
        json={
            "crop_type": "wheat",
            "field_area_ha": 2.0,
            "residue_coverage_pct": 80.0,
            "collection_efficiency_pct": 70.0,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["fresh_biomass_low_t"] < data["fresh_biomass_t"] < data["fresh_biomass_high_t"]
    assert data["collectable_low_t"] < data["collectable_dry_t"] < data["collectable_high_t"]
    assert data["energy_content_gj"] > 0


def test_economics_endpoint_removed():
    res = client.post(
        "/api/economics",
        json={
            "biochar_yield_kg": 100.0,
            "feedstock_dry_kg": 400.0,
            "kiln_type": "retort",
            "transport_km": 10.0,
            "batches_per_year": 12,
        },
    )
    assert res.status_code in (404, 405)


def test_carbon_impact_math_positive_scaling():
    res = client.post(
        "/api/carbon-impact",
        json={
            "crop_type": "wheat",
            "dry_biomass_kg": 1000.0,
            "biochar_yield_fraction": 0.30,
            "carbon_price_inr_per_tco2e": 1200.0,
        },
    )
    assert res.status_code == 200
    data = res.json()
    # Net mitigation vs burning must exceed burning baseline when biochar stores net carbon
    assert data["biochar_sequestered_co2e_kg"] > data["pyrolysis_process_co2e_kg"]
    assert data["net_carbon_removal_kg"] > 0
    assert data["net_avoided_co2e_kg"] > data["burning_co2e_kg"]
    # PM2.5 in grams/kg must match physical mass scale (2.6 g/kg * 1000 kg = 2600 g)
    assert data["net_avoided_pm25_g"] == 2600.0
    assert data["carbon_value_inr"] > 0


def test_dashboard_and_paginated_analyses():
    stats_res = client.get("/api/dashboard-stats")
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert "total_analyses" in stats

    pag_res = client.get("/api/analyses/paginated?page=1&per_page=10")
    assert pag_res.status_code == 200
    pag = pag_res.json()
    assert isinstance(pag["analyses"], list)
    assert pag["page"] == 1


def test_assistant_endpoint_removed():
    res = client.post("/api/chat", json={"message": "Hello"})
    assert res.status_code in (404, 405)


def test_analyze_extended_crop_types_and_exif_stripping():
    img = Image.new("RGB", (64, 64), color=(190, 165, 110))
    exif = img.getexif()
    exif[0x010F] = "TestCameraMaker"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    buf.seek(0)

    for crop_name in ("sugarcane", "rice_husk", "unknown"):
        buf.seek(0)
        res = client.post(
            "/api/analyze",
            data={"crop": crop_name, "area_m2": 1.0},
            files={"image": ("field.jpg", buf, "image/jpeg")},
        )
        assert res.status_code == 200, f"Failed for crop={crop_name}: {res.text}"
        body = res.json()
        assert body["crop"] == crop_name
        assert body["pyrolysis"]["biochar_yield"]["central"] >= 0


def _sample_jpeg_bytes() -> io.BytesIO:
    img = Image.new("RGB", (96, 96), color=(195, 170, 112))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf


def test_vision_classify_detect_and_segment_endpoints():
    buf = _sample_jpeg_bytes()
    cls_res = client.post("/api/classify", files={"image": ("residue.jpg", buf, "image/jpeg")})
    assert cls_res.status_code == 200
    cls_body = cls_res.json()
    assert "predicted_category" in cls_body
    assert isinstance(cls_body["alternatives"], list)

    # High threshold triggers conservative unknown rejection
    buf.seek(0)
    rej = client.post(
        "/api/classify",
        data={"confidence_threshold": "0.99"},
        files={"image": ("residue.jpg", buf, "image/jpeg")},
    )
    assert rej.status_code == 200
    assert rej.json()["predicted_category"] == "unknown"
    assert rej.json()["is_supported"] is False

    buf.seek(0)
    det_res = client.post("/api/detect", files={"image": ("field.jpg", buf, "image/jpeg")})
    assert det_res.status_code == 200
    assert "detections" in det_res.json()

    buf.seek(0)
    seg_res = client.post("/api/segment", files={"image": ("field.jpg", buf, "image/jpeg")})
    assert seg_res.status_code == 200
    seg_body = seg_res.json()
    assert 0.0 <= seg_body["scr"] <= 1.0
    assert "overlay_b64" in seg_body and "mask_b64" in seg_body


def test_modeling_yield_simulator_optuna_and_quality():
    # Phase 5: Yield prediction + out-of-range warning
    yp = client.post(
        "/api/predict-biochar",
        json={
            "feedstock_type": "wheat_straw",
            "dry_mass_kg": 1000.0,
            "moisture_pct": 45.0,
            "temperature_c": 850.0,
            "residence_time_min": 60.0,
            "heating_rate_c_min": 10.0,
        },
    )
    assert yp.status_code == 200
    yp_data = yp.json()
    assert yp_data["estimated_biochar_kg"] > 0
    assert len(yp_data["feature_attributions"]) >= 4
    assert len(yp_data["warnings"]) >= 2

    # Phase 6: Virtual simulator + scenario DB save
    sim = client.post(
        "/api/simulate",
        json={
            "name": "Pytest Sim Scenario",
            "feedstock_type": "rice_straw",
            "feedstock_kg": 800.0,
            "moisture_pct": 15.0,
            "temperature_c": 520.0,
            "residence_time_min": 45.0,
            "heating_rate_c_min": 12.0,
            "kiln_type": "retort",
            "save_scenario": True,
        },
    )
    assert sim.status_code == 200
    sim_data = sim.json()
    assert len(sim_data["scenarios"]) == 4
    assert sim_data["saved_id"] is not None

    sims = client.get("/api/simulations")
    assert sims.status_code == 200
    assert any(s["id"] == sim_data["saved_id"] for s in sims.json())

    # Phase 7: Optuna optimization
    opt = client.post(
        "/api/optimize",
        json={
            "feedstock_type": "maize_stover",
            "feedstock_kg": 500.0,
            "moisture_pct": 14.0,
            "kiln_type": "retort",
            "objective": "balanced",
            "n_trials": 12,
            "max_temp_c": 650.0,
        },
    )
    assert opt.status_code == 200
    opt_data = opt.json()
    assert 350.0 <= opt_data["recommended_temperature_c"] <= 650.0
    assert "baseline_comparison" in opt_data

    # Phase 8: Quality estimation vs manual lab entry
    qe = client.post("/api/quality/estimate", json={"feedstock_type": "rice_husk", "temperature_c": 550.0})
    assert qe.status_code == 200
    assert qe.json()["source_type"] == "mathematical_estimate"

    ql = client.post(
        "/api/quality/lab",
        json={
            "feedstock_type": "rice_husk",
            "temperature_c": 550.0,
            "ph": 8.9,
            "ash_pct": 21.0,
            "fixed_carbon_pct": 52.0,
            "notes": "ASTM proximate test",
        },
    )
    assert ql.status_code == 200
    assert ql.json()["source_type"] == "laboratory_measured"
    assert client.get("/api/quality").status_code == 200


def test_fields_registry():
    # Fields registry create, aggregate, delete
    fld = client.post(
        "/api/fields",
        json={
            "name": "Test Farm Alpha",
            "crop_type": "wheat",
            "area_ha": 3.0,
            "latitude": 30.9,
            "longitude": 75.85,
        },
    )
    assert fld.status_code == 200
    fid = fld.json()["id"]
    assert client.get("/api/fields/regional-summary").status_code == 200
    assert client.delete(f"/api/fields/{fid}").status_code == 200


def test_admin_rbac_research_metrics_csv_and_profile_update():
    # Research metrics public endpoint returns all 4 benchmarks cleanly
    rm = client.get("/api/research/metrics")
    assert rm.status_code == 200
    rm_data = rm.json()
    assert "classifier" in rm_data and "detector" in rm_data and "biochar_regression" in rm_data

    # CSV export
    csv_res = client.get("/api/reports/csv")
    assert csv_res.status_code == 200
    assert "biochar_yield_kg" in csv_res.text

    # Non-admin blocked from /api/admin/overview
    farmer_email = f"f_{uuid.uuid4().hex[:8]}@example.com"
    f_reg = client.post("/api/auth/register", json={"email": farmer_email, "password": "secret123", "name": "Farmer A", "role": "farmer"})
    f_tok = f_reg.json()["access_token"]
    assert client.get("/api/admin/overview", headers={"Authorization": f"Bearer {f_tok}"}).status_code == 403

    # Profile PATCH updates name/org/region
    patch = client.patch(
        "/api/auth/profile",
        headers={"Authorization": f"Bearer {f_tok}"},
        json={"organization": "AgriBiochar Lab", "region": "Punjab"},
    )
    assert patch.status_code == 200
    assert patch.json()["user"]["organization"] == "AgriBiochar Lab"

    # Public /api/auth/register enforces 'farmer' role even when 'admin' or 'researcher' is posted, and stores region
    spoof_email = f"spoof_{uuid.uuid4().hex[:8]}@example.com"
    spoof_reg = client.post(
        "/api/auth/register",
        json={"email": spoof_email, "password": "secret123", "name": "Spoof A", "region": "Karnataka", "role": "admin"},
    )
    assert spoof_reg.status_code == 201
    assert spoof_reg.json()["user"]["role"] == "farmer"
    assert spoof_reg.json()["user"]["region"] == "Karnataka"

    # Single Admin account signs in cleanly and manages registered farmers
    from app.routers.auth import seed_admin_if_missing
    seed_admin_if_missing()
    a_login = client.post("/api/admin/login", json={"email": "admin@agribiochar.local", "password": "Admin@12345"})
    assert a_login.status_code == 200
    a_tok = a_login.json()["access_token"]
    adm_res = client.get("/api/admin/overview", headers={"Authorization": f"Bearer {a_tok}"})
    assert adm_res.status_code == 200
    assert adm_res.json()["counts"]["users"] >= 2

    stats_res = client.get("/api/admin/stats", headers={"Authorization": f"Bearer {a_tok}"})
    assert stats_res.status_code == 200
    assert stats_res.json()["counts"]["farmers"] >= 1

    # Admin Farmer management: /api/admin/users + /api/admin/farmers + /api/admin/analyses + /api/admin/settings
    u_list = client.get(f"/api/admin/users?search={spoof_email}", headers={"Authorization": f"Bearer {a_tok}"})
    assert u_list.status_code == 200
    assert len(u_list.json()["users"]) == 1

    f_list = client.get(f"/api/admin/farmers?search={spoof_email}", headers={"Authorization": f"Bearer {a_tok}"})
    assert f_list.status_code == 200
    assert len(f_list.json()["farmers"]) == 1
    target_id = f_list.json()["farmers"][0]["id"]
    upd = client.patch(
        f"/api/admin/farmers/{target_id}",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"region": "Maharashtra", "is_active": False},
    )
    assert upd.status_code == 200
    assert upd.json()["farmer"]["is_active"] is False
    assert client.post("/api/auth/login-json", json={"email": spoof_email, "password": "secret123"}).status_code == 403

    # Settings persistence and RBAC check
    assert client.get("/api/admin/settings", headers={"Authorization": f"Bearer {f_tok}"}).status_code == 403
    orig_settings = client.get("/api/admin/settings", headers={"Authorization": f"Bearer {a_tok}"}).json()["settings"]
    saved_settings = client.put(
        "/api/admin/settings",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"settings": {"default_carbon_price_inr": "1450"}},
    )
    assert saved_settings.status_code == 200
    assert saved_settings.json()["settings"]["default_carbon_price_inr"] == "1450"
    client.put(
        "/api/admin/settings",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={"settings": {"default_carbon_price_inr": orig_settings.get("default_carbon_price_inr", "1200")}},
    )

    assert client.get("/api/admin/analyses", headers={"Authorization": f"Bearer {a_tok}"}).status_code == 200
    assert client.get("/api/admin/farmers/csv", headers={"Authorization": f"Bearer {a_tok}"}).status_code == 200
    assert client.delete(f"/api/admin/farmers/{target_id}", headers={"Authorization": f"Bearer {a_tok}"}).status_code == 200


def test_lab_ml_predict_biochar_and_spectral_research_metrics():
    rm = client.get("/api/research/metrics")
    assert rm.status_code == 200
    data = rm.json()
    assert "spectral" in data
    assert data["biochar_regression"]["status"] == "evaluated_on_lab_dataset"
    assert data["biochar_regression"]["n_rows"] >= 1000

    pred = client.post(
        "/api/predict-biochar",
        json={
            "feedstock_type": "wheat_straw",
            "dry_mass_kg": 1000.0,
            "moisture_pct": 12.0,
            "ash_pct": 6.5,
            "volatile_matter_pct": 74.0,
            "fixed_carbon_pct": 17.0,
            "carbon_pct": 45.0,
            "temperature_c": 500.0,
            "residence_time_min": 60.0,
            "heating_rate_c_min": 10.0,
        },
    )
    assert pred.status_code == 200
    body = pred.json()
    assert body["source_type"] in {"ml_predicted", "mathematical_estimate"}
    assert body["lab_ml_ready"] is (body["source_type"] == "ml_predicted")
    assert len(body["feature_attributions"]) >= 4


def test_farmer_dashboard_and_my_history_isolated():
    f1_email = f"dash1_{uuid.uuid4().hex[:8]}@example.com"
    f2_email = f"dash2_{uuid.uuid4().hex[:8]}@example.com"
    r1 = client.post("/api/auth/register", json={"email": f1_email, "password": "secret123", "name": "D Farmer 1", "region": "Punjab"})
    r2 = client.post("/api/auth/register", json={"email": f2_email, "password": "secret123", "name": "D Farmer 2", "region": "Bihar"})
    tok1 = r1.json()["access_token"]
    tok2 = r2.json()["access_token"]

    assert client.post("/api/biomass", headers={"Authorization": f"Bearer {tok1}"}, json={"crop_type": "wheat", "field_area_ha": 1.5}).status_code == 200
    assert client.post("/api/carbon-impact", headers={"Authorization": f"Bearer {tok1}"}, json={"crop_type": "wheat", "dry_biomass_kg": 500.0}).status_code == 200

    d1 = client.get("/api/dashboard-stats", headers={"Authorization": f"Bearer {tok1}"}).json()
    d2 = client.get("/api/dashboard-stats", headers={"Authorization": f"Bearer {tok2}"}).json()
    h1 = client.get("/api/my-history", headers={"Authorization": f"Bearer {tok1}"}).json()
    h2 = client.get("/api/my-history", headers={"Authorization": f"Bearer {tok2}"}).json()

    assert d1["activity_counts"]["total"] >= 2
    assert h1["total"] >= 2
    assert d2["activity_counts"]["total"] == 0
    assert h2["total"] == 0


def test_personal_multilingual_farmer_chat_isolation_and_grounding(monkeypatch):
    import app.services.farmer_chatbot as fc_mod

    # Unauthenticated access is blocked (personal per farmer)
    assert client.get("/api/farmer-chat/conversations").status_code == 401
    assert client.post("/api/farmer-chat", json={"message": "Hello"}).status_code == 401

    f1_email = f"chat1_{uuid.uuid4().hex[:8]}@example.com"
    f2_email = f"chat2_{uuid.uuid4().hex[:8]}@example.com"
    r1 = client.post("/api/auth/register", json={"email": f1_email, "password": "secret123", "name": "Chat Farmer 1", "region": "Punjab"})
    r2 = client.post("/api/auth/register", json={"email": f2_email, "password": "secret123", "name": "Chat Farmer 2", "region": "Bihar"})
    tok1 = r1.json()["access_token"]
    tok2 = r2.json()["access_token"]

    # Farmer 1 adds a real field; Farmer 2 has no records
    assert client.post(
        "/api/fields",
        headers={"Authorization": f"Bearer {tok1}"},
        json={"name": "Satluj Plot A", "crop_type": "wheat", "area_ha": 3.0, "latitude": 30.9, "longitude": 75.8, "soil_type": "loamy"},
    ).status_code == 200

    captured_prompts: list[str] = []

    def _fake_groq(prompt, **kwargs):
        captured_prompts.append(prompt)
        return (
            '{"reply": "आपके Satluj Plot A (3.0 ha wheat) के लिए बायोचार को कम्पोस्ट के साथ मिलाकर डालें।",'
            '"detected_language": "Hindi",'
            '"confidence_tier": "grounded_in_farm_records",'
            '"grounded_facts_used": ["Field: Satluj Plot A (3.0 ha wheat)"],'
            '"missing_data_or_caveats": ["Soil NPK lab test not on file"],'
            '"follow_up_questions": ["क्या आपके पास मिट्टी की pH रिपोर्ट है?"]}',
            "openai/gpt-oss-120b",
        )

    monkeypatch.setattr(fc_mod, "generate_groq_content", _fake_groq)

    # Admin blocked from farmer chat
    a_res = client.post("/api/admin/login", json={"email": "admin@agribiochar.local", "password": "Admin@12345"})
    a_tok = a_res.json()["access_token"]
    assert client.post("/api/farmer-chat", headers={"Authorization": f"Bearer {a_tok}"}, json={"message": "hi"}).status_code == 403

    # Farmer 1 chat succeeds & persists thread
    chat1 = client.post(
        "/api/farmer-chat",
        headers={"Authorization": f"Bearer {tok1}"},
        json={"message": "मेरे खेत की गेहूं की पराली के बारे में बताएं", "language": "hi"},
    )
    assert chat1.status_code == 200
    body1 = chat1.json()
    conv_id = body1["conversation_id"]
    assert body1["detected_language"] == "Hindi"
    assert body1["confidence_tier"] == "grounded_in_farm_records"
    assert "Satluj Plot A" in captured_prompts[0]
    assert len(body1["grounded_facts_used"]) == 1

    # Farmer 2 CANNOT see, post to, or delete Farmer 1's conversation
    assert client.get(f"/api/farmer-chat/conversations/{conv_id}", headers={"Authorization": f"Bearer {tok2}"}).status_code == 403
    assert client.post(
        "/api/farmer-chat",
        headers={"Authorization": f"Bearer {tok2}"},
        json={"message": "Continue", "conversation_id": conv_id},
    ).status_code == 403
    assert client.delete(f"/api/farmer-chat/conversations/{conv_id}", headers={"Authorization": f"Bearer {tok2}"}).status_code == 403

    # Farmer 1 lists & deletes own conversation cleanly
    listed1 = client.get("/api/farmer-chat/conversations", headers={"Authorization": f"Bearer {tok1}"})
    assert listed1.status_code == 200
    assert any(c["id"] == conv_id for c in listed1.json()["conversations"])
    assert client.delete(f"/api/farmer-chat/conversations/{conv_id}", headers={"Authorization": f"Bearer {tok1}"}).status_code == 200
