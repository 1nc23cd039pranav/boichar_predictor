"""
schemas.py - Pydantic models for all API request/response bodies.
Every numeric field that originates from estimation or simulation carries a
`_label` note field to be surfaced in the UI.
"""
from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class CropType(str, Enum):
    wheat     = "wheat"
    rice      = "rice"
    maize     = "maize"
    sugarcane = "sugarcane"
    rice_husk = "rice_husk"
    unknown   = "unknown"


class RunMode(str, Enum):
    full  = "full"    # trained weights present
    demo  = "demo"    # placeholder weights – all outputs are synthetic


# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------

class CalibrationResult(BaseModel):
    pixels_per_cm:   float
    detected:        bool
    confidence:      float = Field(ge=0.0, le=1.0)
    failure_reason:  Optional[str] = None
    illumination_method: str = "gray-world"


class SegmentationResult(BaseModel):
    scr:             float = Field(ge=0.0, le=1.0, description="Soil Cover Ratio: residue px / total px")
    dice_score:      Optional[float] = None
    model_used:      str
    mode:            RunMode


class ImageQualityResult(BaseModel):
    score: float = Field(ge=0.0, le=1.0)
    brightness: float = Field(ge=0.0, le=1.0)
    sharpness: float = Field(ge=0.0)
    contrast: float = Field(ge=0.0)
    warnings: List[str] = Field(default_factory=list)
    out_of_distribution: bool = False


class SpectralBand(BaseModel):
    wavelength_nm: int
    reflectance:   float


class SpectralResult(BaseModel):
    bands:          List[SpectralBand]            # 31 bands, 400-1000 nm
    moisture_content: float = Field(ge=0.0, lt=1.0, description="MC as fraction")
    lcr:            float  = Field(gt=0.0, description="Lignin-to-Cellulose Ratio")
    note:           str    = "Estimated from RGB; model trained on sweet-potato data (Agro-HSR). Domain shift applies."
    mc_note:        str    = "Derived from 960-980 nm bands (interpolated). Simulated."
    lcr_note:       str    = "Derived from 680 nm band. Simulated."


class YieldRange(BaseModel):
    low:     float
    central: float
    high:    float
    unit:    str = "kg"
    label:   str = "Simulated biochar yield (low / central / high)"


class PyrolysisResult(BaseModel):
    volume_biomass_m3:  float
    dry_mass_kg:        float
    biochar_yield:      YieldRange
    n_offset_pct:       float = Field(description="Illustrative N-fertiliser offset (%)")
    p_offset_pct:       float = Field(description="Illustrative P-fertiliser offset (%)")
    n_offset_note:      str   = "Illustrative estimate. Not a validated agronomic prescription."
    p_offset_note:      str   = "Illustrative estimate. Not a validated agronomic prescription."
    high_cn_flag:       bool  = Field(description="True when LCR > threshold → legume rotation required")
    r2_synthetic:       Optional[float] = Field(None, description="Self-consistency R² on synthetic data only")
    uncertainty_note:   str   = "Uncertainty propagated via Monte Carlo (±20% height, ±10% MC, ±10% LCR)."
    cut_method:         str   = "default"
    height_rel_uncertainty: float = 0.20
    temperature_c: float = 500.0
    kiln_type: str = "retort"
    temperature_note: str = (
        "Scenario input; yield response is an illustrative assumption, not laboratory calibration."
    )
    carbon_sequestered_kg_co2e: float = 0.0
    avoided_burning_kg_co2e: float = 0.0
    avoided_pm25_g: float = 0.0
    avoided_black_carbon_g: float = 0.0
    carbon_price_inr_per_tco2e: float = 1200.0
    carbon_income: YieldRange = Field(
        default_factory=lambda: YieldRange(low=0.0, central=0.0, high=0.0, unit="INR")
    )
    process_emissions_kg_co2e: float = 0.0
    soil_type: Optional[str] = None
    soil_dose_kg_per_acre: Optional[float] = None
    impact_note: str = (
        "Carbon and burning values are screening estimates and are not carbon-credit methodology results."
    )


class AdvisoryResult(BaseModel):
    recommended_crop:  str
    reasoning:         str
    fertilizer_plan:   str
    soil_impact:       str
    caveats:           str
    crop_handling:     str = ""
    pyrolysis_approach: str = ""
    soil_application:  str = ""
    key_risks:         str = ""
    ai_generated:      bool
    fallback_label:    Optional[str] = None
    advisory_error:    Optional[str] = None
    decision_support_note: str = (
        "This is decision support, not a validated agronomic prescription. "
        "Offsets are illustrative estimates only."
    )


class ClassificationSummary(BaseModel):
    predicted_category: str
    confidence: float
    is_supported: bool
    alternatives: List[dict] = Field(default_factory=list)
    model_version: str = "unknown"
    note: str = ""


class DetectionBox(BaseModel):
    class_name: str
    confidence: float
    bbox_norm: List[float]


class DetectionSummary(BaseModel):
    available: bool
    model_used: str
    instance_count: int = 0
    detections: List[DetectionBox] = Field(default_factory=list)
    note: str = ""


class AnalysisResponse(BaseModel):
    mode:                   RunMode
    crop:                   CropType
    detected_crop_variety:  str = "Detected Crop Residue"
    residue_type:           str = "Post-harvest crop residue"
    detection_confidence:   float = 0.0
    detection_source:       str = "auto"
    is_crop_image:          bool = True
    visual_condition:       str = ""
    non_crop_warning:       Optional[str] = None
    area_m2:                float
    stubble_height_m:       float
    calibration:         CalibrationResult
    image_quality:       ImageQualityResult = Field(
        default_factory=lambda: ImageQualityResult(
            score=1.0,
            brightness=0.5,
            sharpness=0.0,
            contrast=0.0,
        )
    )
    classification:      Optional[ClassificationSummary] = None
    detections:          Optional[DetectionSummary] = None
    segmentation:        SegmentationResult
    spectral:            SpectralResult
    pyrolysis:           PyrolysisResult
    advisory:            AdvisoryResult
    original_image_b64:  Optional[str] = None
    warped_image_b64:    Optional[str] = None
    mask_overlay_b64:    Optional[str] = None
    model_versions:      dict = {}
    simulated_label:     str  = "All outputs are estimated / simulated. See individual field notes."
    evidence:             dict = Field(default_factory=dict)
    confidence_level:    str = "Low"
    confidence_reasons:  List[str] = Field(default_factory=list)
    how_calculated:      List[str] = Field(default_factory=list)
    privacy_note:        str = "Uploaded photos are processed in memory and are not stored."


class ReportRequest(BaseModel):
    analysis: AnalysisResponse
    include_spectral_chart: bool = True


class HealthResponse(BaseModel):
    status:  str = "ok"
    version: str = "0.1.0"


class ModelInfoResponse(BaseModel):
    seg_model:      str
    spectral_model: str
    regression_model: str
    mode:           RunMode
    benchmarks_note: str = (
        "Benchmark targets from the paper are aspirational, not measured against lab data. "
        "See /api/research/metrics and README.md for actual measured values."
    )
    evidence: dict = Field(default_factory=dict)


class AnalysisLog(BaseModel):
    id: int
    created_at: str
    crop: CropType
    area_m2: float
    stubble_height_m: float
    moisture_content: float
    lcr: float
    scr: float
    dry_mass_kg: float
    biochar_yield_kg: float
    n_offset_pct: float
    p_offset_pct: float
    high_cn_flag: bool
    mode: RunMode
