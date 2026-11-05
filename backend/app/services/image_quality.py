"""Quality diagnostics for smartphone field images."""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class ImageQuality:
    score: float
    brightness: float
    sharpness: float
    contrast: float
    warnings: list[str]
    out_of_distribution: bool


def assess_image_quality(bgr: np.ndarray) -> ImageQuality:
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    brightness = float(gray.mean() / 255.0)
    contrast = float(gray.std() / 128.0)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    warnings: list[str] = []
    if brightness < 0.15:
        warnings.append("Image is very dark; move to brighter, even light.")
    elif brightness > 0.92:
        warnings.append("Image is overexposed; avoid direct glare.")
    if sharpness < 35.0:
        warnings.append("Image may be blurry; hold the phone steady and retake.")
    if contrast < 0.12:
        warnings.append("Image has low contrast; include both residue and soil.")

    brightness_score = 1.0 - min(1.0, abs(brightness - 0.5) / 0.5)
    sharpness_score = min(1.0, sharpness / 180.0)
    contrast_score = min(1.0, contrast)
    score = 0.45 * brightness_score + 0.35 * sharpness_score + 0.20 * contrast_score
    out_of_distribution = score < 0.35
    if out_of_distribution:
        warnings.append("Photo may be outside the model's field-photo examples; treat results as low confidence.")
    return ImageQuality(
        score=round(float(score), 3),
        brightness=round(brightness, 3),
        sharpness=round(sharpness, 1),
        contrast=round(contrast, 3),
        warnings=warnings,
        out_of_distribution=out_of_distribution,
    )
