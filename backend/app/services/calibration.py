"""
calibration.py - Reference-card detection and camera calibration service.

Pipeline
--------
1. Illumination normalization (gray-world or CLAHE on L channel).
2. Canny edge detection.
3. Contour approximation → select quadrilateral with correct aspect ratio.
4. Homography estimation (RANSAC) → perspective warp.
5. Compute pixels_per_cm from warped card dimensions.

All steps are documented with units. Failures return a structured error dict
rather than raising exceptions.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Optional, Tuple

import cv2
import numpy as np

from app.config import CARD_WIDTH_CM, CARD_HEIGHT_CM, CARD_ASPECT_RATIO


# ---------------------------------------------------------------------------
# Data-class for results
# ---------------------------------------------------------------------------

@dataclass
class CalibrationOutput:
    """Structured return type; all lengths in pixels unless noted."""
    detected:        bool
    pixels_per_cm:   float           # linear scale factor [px / cm]
    warped_image:    Optional[np.ndarray]   # top-down view of the full scene
    card_warped:     Optional[np.ndarray]   # cropped card only
    homography:      Optional[np.ndarray]   # 3×3 float64 matrix
    confidence:      float = 0.0            # heuristic in [0, 1]
    failure_reason:  str   = ""
    illumination_method: str = "none"
    elapsed_ms:      float = 0.0


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _gray_world(bgr: np.ndarray) -> np.ndarray:
    """
    Gray-world colour-balance assumption.
    Scale each channel so its mean equals the global mean.
    """
    b, g, r = cv2.split(bgr.astype(np.float32))
    mean_all = (b.mean() + g.mean() + r.mean()) / 3.0
    scale = np.array([
        mean_all / (b.mean() + 1e-8),
        mean_all / (g.mean() + 1e-8),
        mean_all / (r.mean() + 1e-8),
    ], dtype=np.float32)
    balanced = np.clip(bgr.astype(np.float32) * scale[[0, 1, 2]], 0, 255)
    return balanced.astype(np.uint8)


def _clahe_l(bgr: np.ndarray) -> np.ndarray:
    """Apply CLAHE to the L channel of LAB colour space."""
    lab  = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe  = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_eq   = clahe.apply(l)
    merged = cv2.merge([l_eq, a, b])
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


def _order_corners(pts: np.ndarray) -> np.ndarray:
    """
    Order four corner points as [top-left, top-right, bottom-right, bottom-left].
    Uses the sum / difference heuristic.
    """
    pts = pts.reshape(4, 2).astype(np.float32)
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    tl = pts[np.argmin(s)]
    br = pts[np.argmax(s)]
    tr = pts[np.argmin(d)]
    bl = pts[np.argmax(d)]
    return np.array([tl, tr, br, bl], dtype=np.float32)


def _aspect_ratio_ok(pts: np.ndarray, tol: float = 0.25) -> bool:
    """
    Return True if the quadrilateral's aspect ratio is within `tol`
    of CARD_ASPECT_RATIO.  Handles both landscape and portrait orientations.
    """
    ordered = _order_corners(pts)
    w = np.linalg.norm(ordered[1] - ordered[0])
    h = np.linalg.norm(ordered[3] - ordered[0])
    if h < 1e-3:
        return False
    ar = w / h
    expected_ar  = CARD_ASPECT_RATIO          # landscape
    expected_ar2 = 1.0 / CARD_ASPECT_RATIO    # portrait
    return (
        abs(ar - expected_ar)  / expected_ar  < tol or
        abs(ar - expected_ar2) / expected_ar2 < tol
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def detect_and_calibrate(
    bgr_image: np.ndarray,
    illumination: str = "gray-world",
    min_card_area_frac: float = 0.005,   # card must be at least 0.5 % of image
    aspect_tol: float = 0.25,
    canny_low:  int = 50,
    canny_high: int = 150,
) -> CalibrationOutput:
    """
    Detect the reference card in `bgr_image` and return calibration data.

    Parameters
    ----------
    bgr_image           : H×W×3 uint8 BGR image (OpenCV convention).
    illumination        : "gray-world" | "clahe" | "none"
    min_card_area_frac  : minimum fraction of image area the card must occupy.
    aspect_tol          : tolerance on card aspect-ratio check (fraction).
    canny_low/high      : thresholds for Canny edge detector.

    Returns
    -------
    CalibrationOutput – inspect `.detected` and `.failure_reason` first.
    """
    t0 = time.perf_counter()

    if bgr_image is None or bgr_image.ndim != 3 or bgr_image.shape[2] != 3:
        return CalibrationOutput(
            detected=False, pixels_per_cm=0.0,
            warped_image=None, card_warped=None, homography=None,
            failure_reason="Invalid image: must be H×W×3 BGR.",
        )

    h_img, w_img = bgr_image.shape[:2]
    min_card_px  = min_card_area_frac * h_img * w_img

    # ---- Illumination normalisation ----
    if illumination == "gray-world":
        norm = _gray_world(bgr_image)
        ill_method = "gray-world"
    elif illumination == "clahe":
        norm = _clahe_l(bgr_image)
        ill_method = "clahe-L"
    else:
        norm = bgr_image.copy()
        ill_method = "none"

    # ---- Edge detection ----
    gray  = cv2.cvtColor(norm, cv2.COLOR_BGR2GRAY)
    blur  = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, canny_low, canny_high)

    # ---- Contour detection ----
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:20]

    best_quad: Optional[np.ndarray] = None
    best_area = 0.0

    for cnt in contours:
        peri  = cv2.arcLength(cnt, closed=True)
        approx = cv2.approxPolyDP(cnt, 0.02 * peri, closed=True)
        if len(approx) != 4:
            continue
        area = cv2.contourArea(approx)
        if area < min_card_px:
            continue
        if not _aspect_ratio_ok(approx, tol=aspect_tol):
            continue
        if area > best_area:
            best_quad = approx
            best_area = area

    if best_quad is None:
        return CalibrationOutput(
            detected=False, pixels_per_cm=0.0,
            warped_image=None, card_warped=None, homography=None,
            failure_reason=(
                "Card not detected. Place the card flat, fully in frame, "
                "and retake. Ensure good lighting and avoid shadows on the card."
            ),
            illumination_method=ill_method,
            elapsed_ms=(time.perf_counter() - t0) * 1e3,
        )

    src_pts = _order_corners(best_quad)

    # ---- Determine card orientation (landscape vs portrait) ----
    w_measured = np.linalg.norm(src_pts[1] - src_pts[0])
    h_measured = np.linalg.norm(src_pts[3] - src_pts[0])
    if w_measured >= h_measured:
        card_w_cm, card_h_cm = CARD_WIDTH_CM, CARD_HEIGHT_CM
    else:
        card_w_cm, card_h_cm = CARD_HEIGHT_CM, CARD_WIDTH_CM

    # ---- Pixels-per-cm from detected card width ----
    pixels_per_cm = w_measured / card_w_cm

    # ---- Homography: map src_pts → canonical card rectangle ----
    card_w_px = int(round(card_w_cm * pixels_per_cm))
    card_h_px = int(round(card_h_cm * pixels_per_cm))

    dst_pts = np.array([
        [0,           0          ],
        [card_w_px-1, 0          ],
        [card_w_px-1, card_h_px-1],
        [0,           card_h_px-1],
    ], dtype=np.float32)

    H, mask = cv2.findHomography(src_pts, dst_pts, method=cv2.RANSAC, ransacReprojThreshold=5.0)
    if H is None:
        return CalibrationOutput(
            detected=False, pixels_per_cm=0.0,
            warped_image=None, card_warped=None, homography=None,
            failure_reason="Homography estimation failed (degenerate point configuration).",
            illumination_method=ill_method,
            elapsed_ms=(time.perf_counter() - t0) * 1e3,
        )

    # ---- Crop the rectified reference card itself ----
    card_warped = cv2.warpPerspective(norm, H, (card_w_px, card_h_px))

    # ---- Warp the ENTIRE scene cleanly (never crop the field down to just the card!) ----
    img_corners = np.array(
        [[[0.0, 0.0]], [[float(w_img), 0.0]], [[float(w_img), float(h_img)]], [[0.0, float(h_img)]]],
        dtype=np.float32,
    )
    transformed = cv2.perspectiveTransform(img_corners, H).reshape(-1, 2)
    min_x, min_y = transformed.min(axis=0)
    max_x, max_y = transformed.max(axis=0)
    span_w = float(max_x - min_x)
    span_h = float(max_y - min_y)

    # Guard against extreme homography blow-up when a skewed background rectangle mimics card AR
    det_ok = abs(float(np.linalg.det(H[:2, :2]))) > 1e-4
    if det_ok and 0.25 * w_img <= span_w <= 2.5 * w_img and 0.25 * h_img <= span_h <= 2.5 * h_img:
        scale = min(1.0, 1400.0 / max(span_w, span_h))
        out_w = max(w_img // 2, int(round(span_w * scale)))
        out_h = max(h_img // 2, int(round(span_h * scale)))
        T_mat = np.array(
            [
                [scale, 0.0, -min_x * scale],
                [0.0, scale, -min_y * scale],
                [0.0, 0.0, 1.0],
            ],
            dtype=np.float64,
        )
        warped_full = cv2.warpPerspective(norm, T_mat @ H, (out_w, out_h), borderMode=cv2.BORDER_REPLICATE)
    else:
        warped_full = norm.copy()

    # ---- Confidence heuristic (ratio of matched inliers) ----
    n_inliers = int(mask.sum()) if mask is not None else 0
    confidence = min(1.0, n_inliers / max(1, len(src_pts)))

    elapsed_ms = (time.perf_counter() - t0) * 1e3

    return CalibrationOutput(
        detected=True,
        pixels_per_cm=pixels_per_cm,
        warped_image=warped_full,
        card_warped=card_warped,
        homography=H,
        confidence=confidence,
        failure_reason="",
        illumination_method=ill_method,
        elapsed_ms=elapsed_ms,
    )
