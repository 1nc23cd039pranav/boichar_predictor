"""
test_robustness.py - Robustness evaluation under degraded conditions:
  - Missing calibration card
  - Tilt / perspective distortion
  - Strong shadows
  - Blur / optical defocus
"""
import io
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.calibration import detect_and_calibrate
from app.services.segmentation import segment_field
from app.services.pyrolysis import compute_yield

client = TestClient(app)


def _create_synthetic_field(with_card: bool = True) -> np.ndarray:
    """Create a 640x480 test image resembling stubble field with optional card."""
    img = np.full((480, 640, 3), (120, 160, 200), dtype=np.uint8)  # BGR yellowish-brown

    # Add residue texture
    rng = np.random.default_rng(42)
    noise = rng.integers(-30, 30, (480, 640, 3), dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    if with_card:
        # Draw a bright rectangular card at center
        cv2.rectangle(img, (260, 200), (380, 280), (240, 240, 240), -1)
        cv2.rectangle(img, (260, 200), (380, 280), (30, 30, 30), 2)

    return img


def test_missing_card_degradation():
    img = _create_synthetic_field(with_card=False)
    calib = detect_and_calibrate(img)
    # Pipeline must not crash; card detected must be False
    assert calib.detected is False
    # Pipeline falls back to original image
    field_image = calib.warped_image if (calib.detected and calib.warped_image is not None) else img
    seg = segment_field(field_image)
    assert 0.0 <= seg["scr"] <= 1.0


def test_shadow_degradation():
    img = _create_synthetic_field(with_card=True)
    # Apply harsh shadow across lower half
    shadowed = img.copy()
    shadowed[240:, :] = (shadowed[240:, :] * 0.4).astype(np.uint8)

    calib = detect_and_calibrate(shadowed)
    field_image = calib.warped_image if (calib.detected and calib.warped_image is not None) else shadowed
    seg = segment_field(field_image)
    assert 0.0 <= seg["scr"] <= 1.0


def test_blur_degradation():
    img = _create_synthetic_field(with_card=True)
    # Severe Gaussian blur (simulating camera out of focus or motion)
    blurred = cv2.GaussianBlur(img, (31, 31), 10)

    calib = detect_and_calibrate(blurred)
    field_image = calib.warped_image if (calib.detected and calib.warped_image is not None) else blurred
    seg = segment_field(field_image)
    assert 0.0 <= seg["scr"] <= 1.0


def test_perspective_tilt():
    img = _create_synthetic_field(with_card=True)
    h, w = img.shape[:2]
    # Apply severe perspective tilt
    src_pts = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst_pts = np.float32([[w * 0.2, h * 0.1], [w * 0.8, h * 0.05], [w * 0.95, h * 0.9], [w * 0.05, h * 0.95]])
    matrix = cv2.getPerspectiveTransform(src_pts, dst_pts)
    tilted = cv2.warpPerspective(img, matrix, (w, h))

    calib = detect_and_calibrate(tilted)
    field_image = calib.warped_image if (calib.detected and calib.warped_image is not None) else tilted
    seg = segment_field(field_image)
    assert 0.0 <= seg["scr"] <= 1.0


def test_end_to_end_api_under_robustness_conditions():
    """End-to-end API test verifying robust execution on distorted image."""
    img = _create_synthetic_field(with_card=False)
    success, encoded = cv2.imencode(".jpg", img)
    assert success

    response = client.post(
        "/api/analyze",
        data={"crop": "wheat", "area_m2": 500.0},
        files={"image": ("field_tilted.jpg", io.BytesIO(encoded.tobytes()), "image/jpeg")},
    )
    assert response.status_code == 200
    res = response.json()
    assert res["calibration"]["detected"] is False
    assert res["segmentation"]["scr"] >= 0.0
    assert res["pyrolysis"]["biochar_yield"]["central"] >= 0.0
