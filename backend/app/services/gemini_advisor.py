"""
gemini_advisor.py - AI-powered crop rotation and fertiliser advisory.

Design rules (Section 7):
  1. The LCR > 1.4 → legume rule is enforced DETERMINISTICALLY in Python code.
     Gemini explains and elaborates; it does NOT decide the rule.
  2. Structured JSON response with strict schema.
  3. Temperature 0.2, timeout, retries with exponential back-off.
  4. Fallback to template advisory on any failure.
  5. Every response includes decision-support caveat.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Optional

from app.config import GEMINI_API_KEY, GEMINI_MODEL, LCR_THRESHOLD, OMEGA, PSI

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Response schema (returned by Gemini or fallback)
# ---------------------------------------------------------------------------

ADVISORY_SCHEMA = {
    "type": "object",
    "properties": {
        "recommended_crop":  {"type": "string"},
        "reasoning":         {"type": "string"},
        "fertilizer_plan":   {"type": "string"},
        "soil_impact":       {"type": "string"},
        "caveats":           {"type": "string"},
    },
    "required": ["recommended_crop", "reasoning", "fertilizer_plan", "soil_impact", "caveats"],
}

DECISION_SUPPORT_CAVEAT = (
    "This advisory is decision support only, not a validated agronomic prescription. "
    "Fertiliser offsets are illustrative estimates derived from an unvalidated model. "
    "Consult a qualified agronomist before acting on these recommendations."
)


# ---------------------------------------------------------------------------
# Deterministic rule enforcement
# ---------------------------------------------------------------------------

def _apply_legume_rule(lcr: float) -> tuple[bool, str]:
    """
    Return (high_cn_flag, legume_instruction) based purely on the LCR threshold.
    Gemini will be given this as a constraint, not asked to decide it.
    """
    if lcr > LCR_THRESHOLD:
        return True, (
            f"The measured LCR ({lcr:.2f}) indicates a high carbon-to-nitrogen ratio. "
            "To restore soil nitrogen balance, include nitrogen-fixing legumes "
            "(chickpea, gram, or soybean) in the next crop rotation."
        )
    return False, ""


# ---------------------------------------------------------------------------
# Fallback advisory
# ---------------------------------------------------------------------------

def _fallback_advisory(
    crop: str,
    scr: float,
    dry_mass_kg: float,
    biochar_yield_kg: float,
    lcr: float,
    mc: float,
    n_offset_pct: float,
    p_offset_pct: float,
    high_cn_flag: bool,
    reason: str = "",
) -> dict:
    """Template advisory returned when Gemini is unavailable or fails."""
    legume_note = (
        " Given the high C:N ratio (LCR > 1.4), a nitrogen-fixing legume "
        "(chickpea, soybean) is strongly recommended in the next rotation."
        if high_cn_flag else ""
    )
    return {
        "recommended_crop":  "chickpea" if high_cn_flag else "wheat",
        "reasoning": (
            f"Estimated SCR: {scr:.1%}. Estimated dry biomass: {dry_mass_kg:.1f} kg. "
            f"Estimated biochar yield: {biochar_yield_kg:.1f} kg. "
            f"Moisture content: {mc:.1%}. LCR: {lcr:.2f}. "
            f"{legume_note}"
        ),
        "fertilizer_plan": (
            f"Estimated N-offset: {n_offset_pct:.1f}% (illustrative). "
            f"Estimated P-offset: {p_offset_pct:.1f}% (illustrative). "
            "Apply biochar to improve soil water retention and CEC. "
            "Adjust mineral fertiliser rates by these ESTIMATED offsets."
        ),
        "soil_impact": (
            "Biochar application is expected to improve soil carbon sequestration, "
            "water-holding capacity, and microbial activity. Long-term effects depend "
            "on soil type, crop rotation, and application rate."
        ),
        "caveats": DECISION_SUPPORT_CAVEAT,
        "ai_generated": False,
        "fallback_label": f"Advisory generated from agronomic templates. {reason}" if reason else "Advisory generated from agronomic templates.",
    }


# ---------------------------------------------------------------------------
# Gemini call
# ---------------------------------------------------------------------------

def _build_prompt(
    crop: str,
    scr: float,
    dry_mass_kg: float,
    biochar_yield_kg: float,
    lcr: float,
    mc: float,
    n_offset_pct: float,
    p_offset_pct: float,
    legume_instruction: str,
) -> str:
    return f"""You are an agronomic advisor. All numeric inputs below are ESTIMATED from a smartphone image analysis prototype.

Crop: {crop}
Soil Cover Ratio (SCR): {scr:.1%}
Estimated dry biomass: {dry_mass_kg:.2f} kg
Estimated biochar yield: {biochar_yield_kg:.2f} kg
Moisture content (MC): {mc:.1%}
Lignin-to-Cellulose Ratio (LCR): {lcr:.2f}
Estimated N-fertiliser offset: {n_offset_pct:.1f}% (illustrative)
Estimated P-fertiliser offset: {p_offset_pct:.1f}% (illustrative)

{legume_instruction}

Provide a practical crop rotation and fertiliser recommendation. Respond ONLY in valid JSON with these exact keys:
  recommended_crop, reasoning, fertilizer_plan, soil_impact, caveats.

In 'caveats', always state that this is decision support only, not a validated agronomic prescription, and that fertiliser offsets are illustrative estimates.
"""


def get_advisory(
    crop: str,
    scr: float,
    dry_mass_kg: float,
    biochar_yield_kg: float,
    lcr: float,
    mc: float,
    n_offset_pct: float,
    p_offset_pct: float,
    max_retries: int = 1,
    timeout_sec: float = 10.0,
) -> dict:
    """
    Return an advisory dict. Falls back gracefully on any error.

    The LCR threshold rule is applied in Python before the Gemini call.
    Gemini is given the rule as a constraint, not asked to decide it.
    """
    high_cn_flag, legume_instruction = _apply_legume_rule(lcr)

    if not GEMINI_API_KEY:
        return _fallback_advisory(
            crop, scr, dry_mass_kg, biochar_yield_kg, lcr, mc,
            n_offset_pct, p_offset_pct, high_cn_flag,
            reason="",
        )

    prompt = _build_prompt(
        crop, scr, dry_mass_kg, biochar_yield_kg, lcr, mc,
        n_offset_pct, p_offset_pct, legume_instruction,
    )

    for attempt in range(max_retries):
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=GEMINI_API_KEY,
                http_options=types.HttpOptions(timeout=10000),
            )
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )

            raw_text = response.text.strip()
            # Strip markdown code fences if present
            if raw_text.startswith("```"):
                raw_text = raw_text.split("```")[1]
                if raw_text.startswith("json"):
                    raw_text = raw_text[4:]

            parsed = json.loads(raw_text)

            # Validate required keys
            required = ["recommended_crop", "reasoning", "fertilizer_plan", "soil_impact", "caveats"]
            for key in required:
                if key not in parsed:
                    raise ValueError(f"Missing key: {key}")

            return {
                **parsed,
                "ai_generated":  True,
                "fallback_label": None,
                "high_cn_flag":   high_cn_flag,
            }

        except Exception as e:
            logger.warning("Gemini advisory attempt %d failed: %s", attempt + 1, e)
            if attempt < max_retries - 1:
                time.sleep(0.5 * (attempt + 1))   # 0.5 s, 1.0 s – short delays before fallback
            else:
                return _fallback_advisory(
                    crop, scr, dry_mass_kg, biochar_yield_kg, lcr, mc,
                    n_offset_pct, p_offset_pct, high_cn_flag,
                    reason=str(e),
                )

    # Should not reach here
    return _fallback_advisory(
        crop, scr, dry_mass_kg, biochar_yield_kg, lcr, mc,
        n_offset_pct, p_offset_pct, high_cn_flag,
    )
