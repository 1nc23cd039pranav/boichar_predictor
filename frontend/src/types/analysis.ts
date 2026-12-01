/**
 * types/analysis.ts
 * 
 * Strict TypeScript interfaces mirroring the backend Pydantic schemas exactly.
 * No `any` types. All simulated/estimated values have companion note fields.
 */

export type CropType = 'wheat' | 'rice' | 'maize' | 'sugarcane' | 'rice_husk' | 'unknown';
export type RunMode  = 'full' | 'demo';
export type KilnType = 'retort' | 'kontiki' | 'batch';
export type SoilType = 'red' | 'black' | 'sandy' | 'loamy';

export interface ClassificationAlternative {
  category: string;
  confidence: number;
}

export interface ClassificationSummary {
  predicted_category: string;
  confidence: number;
  is_supported: boolean;
  alternatives: ClassificationAlternative[];
  model_version: string;
  note: string;
}

export interface DetectionBox {
  class_name: string;
  confidence: number;
  bbox_norm: [number, number, number, number];
}

export interface DetectionSummary {
  available: boolean;
  model_used: string;
  instance_count: number;
  detections: DetectionBox[];
  note: string;
}

export interface CalibrationResult {
  pixels_per_cm:      number;
  detected:           boolean;
  confidence:         number;
  failure_reason:     string | null;
  illumination_method: string;
}

export interface SegmentationResult {
  scr:        number;         // [0, 1] – residue coverage
  dice_score: number | null;
  model_used: string;
  mode:       RunMode;
}

export interface ImageQualityResult {
  score: number;
  brightness: number;
  sharpness: number;
  contrast: number;
  warnings: string[];
  out_of_distribution: boolean;
}

export interface SpectralBand {
  wavelength_nm: number;
  reflectance:   number;
}

export interface SpectralResult {
  bands:            SpectralBand[];
  moisture_content: number;         // fraction [0, 1)
  lcr:              number;         // Lignin-to-Cellulose Ratio
  note:             string;
  mc_note:          string;
  lcr_note:         string;
}

export interface YieldRange {
  low:     number;
  central: number;
  high:    number;
  unit:    string;
  label:   string;
}

export interface PyrolysisResult {
  volume_biomass_m3:  number;
  dry_mass_kg:        number;
  biochar_yield:      YieldRange;
  n_offset_pct:       number;
  p_offset_pct:       number;
  n_offset_note:      string;
  p_offset_note:      string;
  high_cn_flag:       boolean;
  r2_synthetic:       number | null;
  uncertainty_note:   string;
  height_rel_uncertainty?: number;
  temperature_c: number;
  kiln_type: KilnType;
  temperature_note: string;
  carbon_sequestered_kg_co2e: number;
  avoided_burning_kg_co2e: number;
  impact_note: string;
  avoided_pm25_g: number;
  avoided_black_carbon_g: number;
  carbon_price_inr_per_tco2e: number;
  carbon_income: YieldRange;
  process_emissions_kg_co2e: number;
  soil_type: SoilType | null;
  soil_dose_kg_per_acre: number | null;
}

export interface AdvisoryResult {
  recommended_crop:      string;
  crop_handling?:        string;
  pyrolysis_approach?:   string;
  soil_application?:     string;
  key_risks?:            string;
  reasoning:             string;
  fertilizer_plan:       string;
  soil_impact:           string;
  caveats:               string;
  ai_generated:          boolean;
  fallback_label:        string | null;
  advisory_error?:       string | null;
  decision_support_note: string;
}

export interface AnalysisResponse {
  mode:                   RunMode;
  crop:                   CropType;
  detected_crop_variety:  string;
  residue_type:           string;
  detection_confidence:   number;
  detection_source:       string;
  is_crop_image:          boolean;
  visual_condition:       string;
  non_crop_warning?:      string | null;
  area_m2:                number;
  stubble_height_m:    number;
  calibration:         CalibrationResult;
  image_quality:       ImageQualityResult;
  classification?:     ClassificationSummary | null;
  detections?:         DetectionSummary | null;
  segmentation:        SegmentationResult;
  spectral:            SpectralResult;
  pyrolysis:           PyrolysisResult;
  advisory:            AdvisoryResult;
  original_image_b64:  string | null;
  warped_image_b64:    string | null;
  mask_overlay_b64:    string | null;
  model_versions:      Record<string, string>;
  simulated_label:     string;
  evidence:            Record<string, unknown>;
  confidence_level: 'High' | 'Medium' | 'Low';
  confidence_reasons: string[];
  how_calculated: string[];
  privacy_note: string;
}

export interface AnalysisError {
  detail: string;
  status: number;
}
