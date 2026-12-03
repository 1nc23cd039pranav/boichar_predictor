"""
ai_advisor.py - Dynamic, photo-grounded Groq AI agronomic & biochar advisory.

Combines:
  1. Deterministic agronomic rule: LCR > LCR_THRESHOLD forces nitrogen-fixing legume rotation.
  2. Quantitative Python pre-calculations (per-hectare & per-acre dry mass / biochar rates)
     passed verbatim so the LLM never miscalculates unit conversions.
  3. Live Groq structured JSON generation grounded in each photo's exact detected crop
     variety, residue morphology, moisture, LCR, coverage, pyrolysis temperature, kiln type,
     soil type, farmer region, and uncertainty bounds — with strict anti-hallucination rules.
  4. Transparent unavailable notice if live Groq AI cannot respond.
"""
from __future__ import annotations

import logging
from typing import Optional

from app.config import LCR_THRESHOLD
from app.services.groq_client import (
    GroqUnavailableError,
    extract_json_object,
    generate_groq_content,
)

logger = logging.getLogger("biochar.advisory")

ADVISORY_SYSTEM_INSTRUCTION = """
You are a certified agronomic & biochar systems advisor inside the AgriBiochar Intelligence platform.
Provide specific, field-actionable recommendations strictly grounded in the analyzed field photograph and computed metrics below.

CRITICAL ANTI-HALLUCINATION & ACCURACY RULES:
1. Quote ONLY numeric measurements and unit rates explicitly supplied in the prompt. NEVER invent unprovided soil lab NPK values, soil pH/EC figures, rainfall forecasts, seed varieties you did not observe, or market prices.
2. When soil NPK, pH, or local microclimate data are absent, explicitly recommend verifying them via a local soil health card / KVK lab test before adjusting basal fertilizer beyond the screening estimate.
3. If high_cn_flag is true, you MUST recommend a nitrogen-fixing legume crop (e.g. chickpea, lentil, mungbean, soybean, cowpea, pigeonpea) to prevent microbial nitrogen lock-up.
4. If is_crop_image is false, do NOT pretend valid straw was measured; instruct the farmer to retake a clear daylight field residue photo while keeping fields concise and safe.
5. Respect the requested output language for the text values while keeping the JSON keys strictly in English.

Return valid JSON only (no markdown fences) with these exact string fields:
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
            f"MANDATORY AGRONOMIC RULE: LCR is {lcr:.2f} (> {LCR_THRESHOLD}). "
            "Slow-decomposing high-lignin residue immobilizes soil nitrogen. "
            "You MUST set recommended_crop to a nitrogen-fixing legume (e.g. Chickpea, Lentil, Mungbean, Soybean, or Cowpea) "
            "and advise pre-charging biochar with compost/FYM or urea before incorporation."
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
    yield_low_kg: float,
    yield_high_kg: float,
    lcr: float,
    mc: float,
    n_offset_pct: float,
    p_offset_pct: float,
    carbon_sequestered_kg_co2e: float,
    avoided_burning_kg_co2e: float,
    avoided_pm25_g: float,
    temperature_c: float,
    kiln_type: str,
    area_m2: float,
    stubble_height_m: float,
    soil_type: Optional[str],
    soil_dose_kg_per_acre: Optional[float],
    next_crop: Optional[str],
    farmer_region: Optional[str],
    detection_confidence: Optional[float],
    language: str,
    legume_instruction: str,
) -> str:
    area_ha = max(area_m2 / 10000.0, 1e-4)
    area_acre = max(area_m2 / 4046.86, 1e-4)
    dry_t_per_ha = (dry_mass_kg / 1000.0) / area_ha
    biochar_kg_per_acre = biochar_yield_kg / area_acre
    conf_note = f"{detection_confidence * 100:.0f}%" if detection_confidence is not None else "n/a"

    context_lines = [
        f"- Analyzed plot area: {area_m2:.1f} m2 ({area_acre:.3f} acres / {area_ha:.4f} ha), stubble height {stubble_height_m:.2f} m",
        f"- Auto-detected crop & residue: {detected_crop_variety} (canonical: {crop}, confidence: {conf_note})",
        f"- Residue morphology: {residue_type}",
        f"- Visual field condition from photo: {visual_condition or 'Not reported'}",
        f"- Valid agricultural residue scene: {is_crop_image}",
        f"- Farmer region on profile: {farmer_region}" if farmer_region else "- Farmer region on profile: Not specified",
        f"- Selected soil type: {soil_type}" if soil_type else "- Selected soil type: Not specified (soil lab test recommended)",
        f"- Farmer intended next crop: {next_crop}" if next_crop else "- Farmer intended next crop: Open for recommendation",
    ]
    if soil_dose_kg_per_acre is not None and soil_type:
        context_lines.append(f"- Model soil-adjusted dose guidance: ~{soil_dose_kg_per_acre:.0f} kg/acre ({soil_type} soil)")

    lang_note = (
        f"Write every JSON value naturally in language '{language}'."
        if language and language.strip().lower() not in ("en", "english", "auto")
        else "Write every JSON value in clear, farmer-friendly English."
    )

    return f"""
Analyze this farmer's field residue inspection and generate structured agronomic JSON:

FIELD, VISION & FARMER CONTEXT:
{chr(10).join(context_lines)}

MEASURED / ESTIMATED TELEMETRY (USE EXACT NUMBERS):
- Residue soil cover (SCR): {scr * 100:.1f}%
- Dry extractable biomass: {dry_mass_kg:.2f} kg for this {area_m2:.1f} m2 plot ({dry_t_per_ha:.2f} t/ha equivalent)
- Estimated moisture content (MC): {mc * 100:.1f}%
- Lignin-to-cellulose ratio (LCR): {lcr:.2f} (high C:N threshold = {LCR_THRESHOLD})
- Biochar yield forecast ({kiln_type} kiln @ {temperature_c:.0f} °C): {biochar_yield_kg:.2f} kg central (P10–P90 band: {yield_low_kg:.2f}–{yield_high_kg:.2f} kg; ~{biochar_kg_per_acre:.1f} kg/acre rate)
- Screening CO2e storage: {carbon_sequestered_kg_co2e:.2f} kg CO2e; avoided open-burning: {avoided_burning_kg_co2e:.2f} kg CO2e & {avoided_pm25_g:.1f} g PM2.5
- Screening nutrient offset headroom: {n_offset_pct:.1f}% N, {p_offset_pct:.1f}% P
{legume_instruction}

{lang_note}
Field instructions:
1. "recommended_crop": single clear next crop name (honor farmer preference ONLY if agronomy + legume guardrail permit).
2. "crop_handling": practical harvest/collection, sun-drying target (<18–20% if MC {mc * 100:.1f}% is higher), chopping/baling guidance for {detected_crop_variety} at {scr * 100:.1f}% cover ({dry_mass_kg:.2f} kg plot mass).
3. "pyrolysis_approach": actionable temperature-band, air-intake/smoke-curbing, and quenching guidance for {kiln_type} at {temperature_c:.0f} °C producing {biochar_yield_kg:.2f} kg ({yield_low_kg:.2f}–{yield_high_kg:.2f} kg range).
4. "soil_application": practical pre-charging with FYM/compost and incorporation depth/timing for {biochar_yield_kg:.2f} kg biochar ({'suited to ' + soil_type + ' soil' if soil_type else 'adapted after local soil check'}).
5. "key_risks": factual risks for {detected_crop_variety} (e.g., nitrogen immobilization if LCR {lcr:.2f} > {LCR_THRESHOLD}, high-ash/silica slagging for rice straw/husk above 600 °C, excess moisture smoke if MC > 20%).
6. "reasoning": 2-3 tight sentences linking LCR {lcr:.2f}, MC {mc * 100:.1f}%, {detected_crop_variety}, and soil/region context to the rotation decision.
7. "fertilizer_plan": N (-{n_offset_pct:.1f}%) and P (-{p_offset_pct:.1f}%) balancing reminder — clarify these are screening estimates requiring a local soil NPK test.
8. "soil_impact": expected porosity/water retention benefit and ~{carbon_sequestered_kg_co2e:.1f} kg CO2e stored + {avoided_burning_kg_co2e:.1f} kg CO2e burning avoided.
9. "caveats": concise disclosure that pixel SCR, RGB spectral MC/LCR, and yields are decision-support screening estimates, not lab measurements.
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
    """Honest deterministic screening note returned ONLY when live Groq AI is unreachable."""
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
        "reasoning": f"Live Groq AI was unavailable ({reason}). Based on detected {label} with LCR {lcr:.2f} and MC {mc * 100:.1f}%, {rec_crop} fits the screening rule.",
        "fertilizer_plan": f"Estimated screening N/P offsets: up to {n_offset_pct:.1f}% N and {p_offset_pct:.1f}% P once confirmed by a soil test.",
        "soil_impact": f"Incorporating {biochar_yield_kg:.1f} kg biochar improves water holding capacity and organic carbon stability.",
        "caveats": f"Live Groq AI unavailable ({reason}). Re-run analysis once connectivity recovers for full image-tailored advice.",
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
    avoided_burning_kg_co2e: float = 0.0,
    avoided_pm25_g: float = 0.0,
    temperature_c: float = 500.0,
    kiln_type: str = "retort",
    area_m2: float = 1.0,
    stubble_height_m: float = 0.08,
    yield_low_kg: Optional[float] = None,
    yield_high_kg: Optional[float] = None,
    soil_type: Optional[str] = None,
    soil_dose_kg_per_acre: Optional[float] = None,
    next_crop: Optional[str] = None,
    farmer_region: Optional[str] = None,
    detection_confidence: Optional[float] = None,
    language: str = "en",
) -> dict:
    """Generate unique, grounded per-image advisory via live Groq structured JSON."""
    high_cn_flag, legume_instruction = _apply_legume_rule(lcr)
    variety_label = detected_crop_variety or crop.replace("_", " ").title()
    y_low = biochar_yield_kg * 0.8 if yield_low_kg is None else yield_low_kg
    y_high = biochar_yield_kg * 1.2 if yield_high_kg is None else yield_high_kg

    prompt = _build_prompt(
        crop=crop,
        detected_crop_variety=variety_label,
        residue_type=residue_type,
        visual_condition=visual_condition,
        is_crop_image=is_crop_image,
        scr=scr,
        dry_mass_kg=dry_mass_kg,
        biochar_yield_kg=biochar_yield_kg,
        yield_low_kg=y_low,
        yield_high_kg=y_high,
        lcr=lcr,
        mc=mc,
        n_offset_pct=n_offset_pct,
        p_offset_pct=p_offset_pct,
        carbon_sequestered_kg_co2e=carbon_sequestered_kg_co2e,
        avoided_burning_kg_co2e=avoided_burning_kg_co2e,
        avoided_pm25_g=avoided_pm25_g,
        temperature_c=temperature_c,
        kiln_type=kiln_type,
        area_m2=area_m2,
        stubble_height_m=stubble_height_m,
        soil_type=soil_type,
        soil_dose_kg_per_acre=soil_dose_kg_per_acre,
        next_crop=next_crop,
        farmer_region=farmer_region,
        detection_confidence=detection_confidence,
        language=language,
        legume_instruction=legume_instruction,
    )

    try:
        raw_text, model_used = generate_groq_content(
            prompt,
            temperature=0.22,
            system_instruction=ADVISORY_SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            timeout_ms=25000,
        )
        data = extract_json_object(raw_text)
        if not data or not data.get("recommended_crop"):
            raise GroqUnavailableError("Groq returned empty or non-JSON advisory structure.")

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
    except GroqUnavailableError as exc:
        reason = str(exc)
        logger.warning("Groq advisory unavailable: %s", reason)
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
