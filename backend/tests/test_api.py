"""
test_api.py - Test FastAPI endpoints using TestClient.
"""
import io
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data


def test_model_info():
    response = client.get("/api/model-info")
    assert response.status_code == 200
    data = response.json()
    assert "mode" in data
    assert "seg_model" in data
    assert "spectral_model" in data
    assert "regression_model" in data


def test_analysis_is_saved_to_sqlite():
    img = Image.new("RGB", (64, 64), color=(180, 160, 120))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    response = client.post(
        "/api/analyze",
        data={"crop": "maize", "area_m2": 2.5, "stubble_height": 0.12},
        files={"image": ("field.jpg", buf, "image/jpeg")},
    )
    assert response.status_code == 200

    logs_response = client.get("/api/analyses?limit=1")
    assert logs_response.status_code == 200
    latest = logs_response.json()[0]
    assert latest["crop"] == "maize"
    assert latest["area_m2"] == 2.5
    assert latest["biochar_yield_kg"] >= 0
    assert "original_image_b64" not in latest


def test_analyze_field_minimal():
    # Create a small valid test image (RGB)
    img = Image.new("RGB", (100, 100), color=(180, 160, 120))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    files = {"image": ("field.jpg", buf, "image/jpeg")}
    data = {
        "crop": "wheat",
        "field_area_m2": 1000.0,
        "stubble_height_m": 0.08,
    }

    response = client.post("/api/analyze", data=data, files=files)
    assert response.status_code == 200
    res = response.json()
    assert res["crop"] == "wheat"
    assert "calibration" in res
    assert "segmentation" in res
    assert "spectral" in res
    assert "pyrolysis" in res
    assert "advisory" in res
    assert res["pyrolysis"]["biochar_yield"]["central"] >= 0
    assert "image_quality" in res
    assert "carbon_sequestered_kg_co2e" in res["pyrolysis"]
    assert res["pyrolysis"]["kiln_type"] == "retort"


def test_analyze_invalid_crop():
    img = Image.new("RGB", (64, 64), color=(100, 100, 100))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    files = {"image": ("field.jpg", buf, "image/jpeg")}
    data = {"crop": "unsupported_crop"}

    response = client.post("/api/analyze", data=data, files=files)
    assert response.status_code == 422


def test_analyze_auto_crop_detection_without_crop_param():
    img = Image.new("RGB", (96, 96), color=(190, 165, 110))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    response = client.post(
        "/api/analyze",
        data={"area_m2": 2.0},
        files={"image": ("field.jpg", buf, "image/jpeg")},
    )
    assert response.status_code == 200
    body = response.json()
    assert "detected_crop_variety" in body
    assert "residue_type" in body
    assert "detection_confidence" in body
    assert "crop_handling" in body["advisory"]
    assert "pyrolysis_approach" in body["advisory"]
    assert "soil_application" in body["advisory"]
    assert "key_risks" in body["advisory"]


def test_report_generation():
    # First get an analysis result
    img = Image.new("RGB", (80, 80), color=(150, 130, 90))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    files = {"image": ("field.jpg", buf, "image/jpeg")}
    data = {"crop": "rice"}

    analysis_res = client.post("/api/analyze", data=data, files=files)
    assert analysis_res.status_code == 200
    analysis_data = analysis_res.json()

    # Now request the PDF report
    report_req = {
        "analysis": analysis_data,
        "notes": "Field test run",
    }
    report_res = client.post("/api/report", json=report_req)
    assert report_res.status_code == 200
    assert report_res.headers["content-type"] == "application/pdf"
    assert len(report_res.content) > 1000  # valid non-empty PDF
