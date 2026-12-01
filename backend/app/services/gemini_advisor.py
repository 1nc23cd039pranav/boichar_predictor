"""
gemini_advisor.py - Dynamic, image-grounded AI agronomic & biochar advisory.

Combines:
  1. Deterministic agronomic rule: LCR > LCR_THRESHOLD forces nitrogen-fixing legume rotation.
  2. Live Gemini structured JSON generation grounded on each image's exact detected crop
     variety, residue condition, moisture, LCR, coverage, pyrolysis temperature, and yield.
  3. Honest, transparent unavailable status if the AI service is offline or misconfigured
     (never hides upstream failure with identical canned text).
"""
from __future__ import annotations

import logging
from typing import Optional

from app.config import LCR_THRESHOLD
from app.services.gemini_client import (
    GeminiUnavailableError,
    extract_json_object,
    generate_gemini_content,
)

logger = logging.getLogger("biochar.advisory")

ADVISORY_SYSTEM_INSTRUCTION = """
You are an agronomic & biochar systems advisor inside the AgriBiochar Intelligence platform.
You provide deeply specific, field-actionable recommendations grounded strictly in the analyzed field photo and metrics provided.
Never return generic boilerplate. Every single section MUST reference the exact detected crop variety, residue state, moisture content, LCR, coverage, and biochar yield numbers supplied in the input.
If high_cn_flag is true, you MUST recommend a nitrogen-fixing legume crop (e.g. chickpea, lentil, mungbean, soybean, cowpea) to avoid nitrogen lock-up.
Return valid JSON only with these string fields:
{
  "recommended_crop": "...",
  "crop_handling": "...",
  "pyrolysis_approach": "...",
  "soil_application": "...",
  "key_risks": "...",
  "reasoning": "...",
  "fertilizer_plan": "...",
  "soil_impact": "...",
  "caveats": "..."
}
""".strip()


def _apply_legume_rule(lcr: float) -> tuple[bool, str]:
    """Return (high_cn_flag, constraint_instruction) based on LCR threshold."""
    if lcr > LCR_THRESHOLD:
        return True, (
            f"IMPORTANT RULE: LCR is {lcr:.2f} (exceeds {LCR_THRESHOLD}). "
            "Slow-decomposing high-lignin residue will immobilise soil nitrogen. "
            "You MUST set recommended_crop to a nitrogen-fixing legume (e.g. chickpea, lentil, mungbean, or soybean)."
        )
    return False, ""


def _build_prompt(
    *,
    crop: str,
    detected_crop_variety: str,
    residue_type: str,
    visual_condition: str,
    is_crop_image: bool,
    scr: float,
    dry_mass_kg: float,
    biochar_yield_kg: float,
    lcr: float,
    mc: float,
    n_offset_pct: float,
    p_offset_pct: float,
    carbon_sequestered_kg_co2e: float,
    temperature_c: float,
    kiln_type: str,
    legume_instruction: str,
) -> str:
    return f"""
Analyze this farmer's post-harvest field inspection and return structured JSON recommendations:

FIELD & VISION OBSERVATIONS:
- Auto-detected crop variety: {detected_crop_variety} (canonical category: {crop})
- Residue morphology: {residue_type}
- Visual field condition from photo: {visual_condition or 'Not reported'}
- Valid agricultural residue scene: {is_crop_image}
- Residue soil coverage (SCR): {scr * 100:.1f}%
- Dry extractable biomass: {dry_mass_kg:.2f} kg

SPECTRAL & PYROLYSIS ESTIMATES:
- Estimated moisture content (MC): {mc * 100:.1f}%
- Lignin-to-cellulose ratio (LCR): {lcr:.2f} (high C:N threshold = {LCR_THRESHOLD})
- Biochar yield estimate: {biochar_yield_kg:.2f} kg using {kiln_type} kiln at {temperature_c:.0f} °C
- Estimated CO2e sequestration: {carbon_sequestered_kg_co2e:.2f} kg CO2e
- Estimated nutrient offset headroom: {n_offset_pct:.1f}% Nitrogen, {p_offset_pct:.1f}% Phosphorus
{legume_instruction}

Write concise, farmer-friendly, crop-specific advice referencing these exact measurements:
1. "recommended_crop": single crop name (e.g. "Chickpea" or "Mustard" or "Maize")
2. "crop_handling": how to collect, pre-dry, chop, or bundle {detected_crop_variety} at {mc * 100:.1f}% moisture and {scr * 100:.1f}% cover
3. "pyrolysis_approach": optimal charring method & temperature control with {kiln_type} at {temperature_c:.0f} °C specifically for {detected_crop_variety}
4. "soil_application": dose & timing to apply {biochar_yield_kg:.2f} kg biochar (pre-charge with compost/slurry if high C:N)
5. "key_risks": specific agronomic or smoke/silica/moisture cautions for {detected_crop_variety}
6. "reasoning": 2-3 sentences linking LCR {lcr:.2f}, moisture {mc * 100:.1f}%, and {detected_crop_variety} properties to the next crop choice
7. "fertilizer_plan": N (-{n_offset_pct:.1f}%) and P (-{p_offset_pct:.1f}%) balancing guidance with soil testing
8. "soil_impact": expected moisture retention, CEC, and ~{carbon_sequestered_kg_co2e:.1f} kg CO2e carbon benefit
9. "caveats": remind that spectral MC/LCR and biochar yields are screening estimates requiring local soil verification.
""".strip()


def _unavailable_advisory(
    *,
    crop: str,
    detected_crop_variety: str,
    scr: float,
    dry_mass_kg: float,
    biochar_yield_kg: float,
    lcr: float,
    mc: float,
    n_offset_pct: float,
    p_offset_pct: float,
    high_cn_flag: bool,
    reason: str,
) -> dict:
    """
    Honest deterministic summary returned ONLY when Gemini AI cannot be reached.
    Clearly marks ai_generated=False and surfaces advisory_error for the UI banner.
    """
    label = detected_crop_variety or crop.replace("_", " ").title()
    rec_crop = "chickpea" if high_cn_flag else ("maize" if crop == "wheat" else "wheat")
    mc_note = (
        f"Air-dry {label} below 20% moisture before kilning (currently estimated at {mc * 100:.1f}%)."
        if mc > 0.22
        else f"Moisture ({mc * 100:.1f}%) is within slow-pyrolysis operating range for {label}."
    )
    cn_note = (
        f"LCR ({lcr:.2f}) exceeds {LCR_THRESHOLD}, creating temporary nitrogen immobilization risk; pair biochar with compost or legume rotation."
        if high_cn_flag
        else f"LCR ({lcr:.2f}) indicates balanced lignocellulosic decomposition for {label}."
    )
    return {
        "recommended_crop": rec_crop,
        "crop_handling": f"Collect {label} across ~{scr * 100:.1f}% cover ({dry_mass_kg:.1f} kg dry mass). {mc_note}",
        "pyrolysis_approach": f"Run controlled low-oxygen retort/kon-tiki pyrolysis (450–550 °C) suited to {label} to minimize white smoke and recover ~{biochar_yield_kg:.1f} kg char.",
        "soil_application": f"Pre-charge {biochar_yield_kg:.1f} kg biochar with FYM/compost before shallow soil incorporation ahead of {rec_crop}.",
        "key_risks": cn_note,
        "reasoning": f"Live Gemini AI was unavailable ({reason}). Based on detected {label} with LCR {lcr:.2f} and MC {mc * 100:.1f}%, {rec_crop} fits the screening rule.",
        "fertilizer_plan": f"Estimated screening N/P offsets: up to {n_offset_pct:.1f}% N and {p_offset_pct:.1f}% P once confirmed by a soil test.",
        "soil_impact": f"Incorporating {biochar_yield_kg:.1f} kg biochar improves water holding capacity and organic carbon stability.",
        "caveats": f"Live Gemini AI unavailable ({reason}). Re-run analysis once connectivity recovers for full image-tailored advice.",
        "ai_generated": False,
        "fallback_label": "Live AI Unavailable (Metric Screening Note)",
        "advisory_error": reason,
    }


def get_advisory(
    crop: str,
    scr: float,
    dry_mass_kg: float,
    biochar_yield_kg: float,
    lcr: float,
    mc: float,
    n_offset_pct: float,
    p_offset_pct: float,
    *,
    detected_crop_variety: Optional[str] = None,
    residue_type: str = "Post-harvest crop residue",
    visual_condition: str = "",
    is_crop_image: bool = True,
    carbon_sequestered_kg_co2e: float = 0.0,
    temperature_c: float = 500.0,
    kiln_type: str = "retort",
) -> dict:
    """
    Generate unique per-image advisory via live Gemini structured JSON.
    """
    high_cn_flag, legume_instruction = _apply_legume_rule(lcr)
    variety_label = detected_crop_variety or crop.replace("_", " ").title()

    prompt = _build_prompt(
        crop=crop,
        detected_crop_variety=variety_label,
        residue_type=residue_type,
        visual_condition=visual_condition,
        is_crop_image=is_crop_image,
        scr=scr,
        dry_mass_kg=dry_mass_kg,
        biochar_yield_kg=biochar_yield_kg,
        lcr=lcr,
        mc=mc,
        n_offset_pct=n_offset_pct,
        p_offset_pct=p_offset_pct,
        carbon_sequestered_kg_co2e=carbon_sequestered_kg_co2e,
        temperature_c=temperature_c,
        kiln_type=kiln_type,
        legume_instruction=legume_instruction,
    )

    try:
        raw_text, model_used = generate_gemini_content(
            prompt,
            temperature=0.3,
            system_instruction=ADVISORY_SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            timeout_ms=25000,
        )
        data = extract_json_object(raw_text)
        if not data or not data.get("recommended_crop"):
            raise GeminiUnavailableError("Gemini returned empty or non-JSON advisory structure.")

        if high_cn_flag:
            legumes = ("chickpea", "lentil", "mung", "soybean", "cowpea", "pea", "clover", "gram", "pigeon", "groundnut", "bean")
            if not any(leg in str(data.get("recommended_crop", "")).lower() for leg in legumes):
                data["recommended_crop"] = "chickpea"
                data["reasoning"] = (
                    f"[LCR > {LCR_THRESHOLD} legume rule applied] " + str(data.get("reasoning", ""))
                )

        required_fields = (
            "recommended_crop",
            "crop_handling",
            "pyrolysis_approach",
            "soil_application",
            "key_risks",
            "reasoning",
            "fertilizer_plan",
            "soil_impact",
            "caveats",
        )
        result = {field: str(data.get(field) or "").strip() for field in required_fields}
        result["ai_generated"] = True
        result["fallback_label"] = f"Live AI ({model_used})"
        result["advisory_error"] = None
        return result
    except GeminiUnavailableError as exc:
        reason = str(exc)
        logger.warning("Gemini advisory unavailable: %s", reason)
        return _unavailable_advisory(
            crop=crop,
            detected_crop_variety=variety_label,
            scr=scr,
            dry_mass_kg=dry_mass_kg,
            biochar_yield_kg=biochar_yield_kg,
            lcr=lcr,
            mc=mc,
            n_offset_pct=n_offset_pct,
            p_offset_pct=p_offset_pct,
            high_cn_flag=high_cn_flag,
            reason=reason,
        )
