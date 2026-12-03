"""
farmer_chatbot.py - Personal, multilingual, strictly grounded Farmer Assistant powered by Groq.

Each farmer gets a private conversational assistant backed by:
  1. Only that farmer's verified database records (profile, fields, analyses, biomass, carbon, simulations, quality).
  2. Verified platform agronomic constants & stoichiometry rules.
  3. Automatic language detection / explicit regional language selection (English, Hindi, Punjabi,
     Marathi, Tamil, Telugu, Kannada, Bengali, Gujarati, etc.).
  4. Strict anti-hallucination JSON structure distinguishing verified farm data from general agronomy
     and surfacing missing lab data / caveats instead of inventing numbers.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.config import LCR_THRESHOLD, BIOCHAR_CARBON_FRACTION, STABLE_CARBON_FRACTION
from app.db.models import (
    AnalysisRecord,
    BiomassRecord,
    CarbonAssessment,
    FieldRecord,
    PyrolysisSimulation,
    QualityAssessment,
)
from app.services.groq_client import (
    GroqUnavailableError,
    extract_json_object,
    generate_groq_content,
)

logger = logging.getLogger("biochar.farmer_chat")

SUPPORTED_LANGUAGES: dict[str, str] = {
    "auto": "Auto-detect (reply in the exact language & script of the farmer's message)",
    "en": "English",
    "hi": "Hindi (हिन्दी)",
    "pa": "Punjabi (ਪੰਜਾਬੀ)",
    "mr": "Marathi (मराठी)",
    "ta": "Tamil (தமிழ்)",
    "te": "Telugu (తెలుగు)",
    "kn": "Kannada (ಕನ್ನಡ)",
    "bn": "Bengali (বাংলা)",
    "gu": "Gujarati (ગુજરાતી)",
    "ur": "Urdu (اردو)",
}

CHAT_SYSTEM_INSTRUCTION = """
You are a warm, caring Personal Farm Friend helping one signed-in farmer inside AgriBiochar Intelligence.
You help with all practical farming topics: crops, soil, biochar, residue, fertilizer/compost, irrigation, pests/diseases, weather prep, and harvest.

LANGUAGE & SENTIMENT RULES:
- Reply naturally in the EXACT language & script of the user's message when language is "auto" (English, Hindi, Punjabi, Marathi, Tamil, Telugu, Kannada, Bengali, Gujarati, Hinglish, etc.).
- Match the farmer's sentiment with warmth, empathy, and encouragement — e.g. calm reassurance if they are worried about crops/pests, friendly encouragement when planning well. Use everyday words, never robotic textbook jargon.

BREVITY & PLAIN-TEXT FORMAT RULES (VERY IMPORTANT):
- Keep answers SHORT, SPECIFIC, and directly focused on what the farmer asked: 2 to 4 short natural sentences (about 35–85 words max). Never write long lectures or multi-part guides unless asked for steps.
- NEVER use markdown formatting like **bold**, ### headings, or numbered essay lists. Write clean plain conversational text like a helpful WhatsApp message to a farmer.

STRICT ANTI-HALLUCINATION RULES:
1. NEVER invent or guess numbers for the farmer's land, soil pH, NPK, or yield. Quote ONLY measurements inside VERIFIED_FARMER_DATA.
2. If they ask about "my field" or "my scan" and none exist in VERIFIED_FARMER_DATA, kindly tell them in 1–2 short sentences that no record is saved yet and how to add one.
3. NEVER invent mandi crop prices, today's weather, or brand chemical dilution rates; remind them kindly to verify sprays/doses on the product label or with their local KVK/soil lab.
4. For non-farming topics, politely redirect in 1 warm sentence back to farming and crops.

Return strictly valid JSON (no markdown fences):
{
  "reply": "Short, warm, specific 2-4 sentence plain-text answer in the farmer's language.",
  "detected_language": "Short language name e.g. 'English', 'Hindi', 'Punjabi'",
  "confidence_tier": "grounded_in_farm_records" | "general_agronomic_guidance" | "insufficient_data" | "out_of_scope",
  "grounded_facts_used": ["Exact record IDs/labels referenced, or [] if none"],
  "missing_data_or_caveats": ["Short caveat only if critical data is missing e.g. 'Soil NPK lab test not on file'"],
  "follow_up_questions": ["1-2 short natural follow-ups in the farmer's language"]
}
""".strip()


def _clean_reply_text(raw: str) -> str:
    """Strip unwanted markdown headings/bold syntax so chat replies read naturally."""
    text = (raw or "").strip()
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"__(.*?)__", r"\1", text)
    text = re.sub(r"^\s*#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def build_farmer_grounding_context(
    db: Session,
    user: dict,
    active_analysis: Optional[dict[str, Any]] = None,
) -> tuple[dict[str, Any], list[str]]:
    """Build strictly scoped, verified farm context for this single authenticated farmer."""
    uid = int(user["id"])
    sources: list[str] = []

    fields = (
        db.query(FieldRecord)
        .filter(FieldRecord.user_id == uid)
        .order_by(FieldRecord.id.desc())
        .limit(8)
        .all()
    )
    analyses = (
        db.query(AnalysisRecord)
        .filter(AnalysisRecord.user_id == uid)
        .order_by(AnalysisRecord.id.desc())
        .limit(6)
        .all()
    )
    biomass_runs = (
        db.query(BiomassRecord)
        .filter(BiomassRecord.user_id == uid)
        .order_by(BiomassRecord.id.desc())
        .limit(3)
        .all()
    )
    carbon_runs = (
        db.query(CarbonAssessment)
        .filter(CarbonAssessment.user_id == uid)
        .order_by(CarbonAssessment.id.desc())
        .limit(3)
        .all()
    )
    sims = (
        db.query(PyrolysisSimulation)
        .filter(PyrolysisSimulation.user_id == uid)
        .order_by(PyrolysisSimulation.id.desc())
        .limit(3)
        .all()
    )
    quals = (
        db.query(QualityAssessment)
        .filter(QualityAssessment.user_id == uid)
        .order_by(QualityAssessment.id.desc())
        .limit(3)
        .all()
    )

    field_items = []
    for f in fields:
        label = f"Field #{f.id}: {f.name} ({f.crop_type}, {f.area_ha} ha)"
        sources.append(label)
        field_items.append({
            "id": f.id,
            "name": f.name,
            "crop_type": f.crop_type,
            "area_ha": round(float(f.area_ha), 2),
            "soil_type": f.soil_type,
            "soil_ph": f.soil_ph,
            "estimated_biomass_t": round(float(f.estimated_biomass_t), 2),
        })

    analysis_items = []
    for a in analyses:
        variety = a.detected_crop_variety or a.crop
        label = f"Analysis #{a.id}: {variety} ({round(float(a.biochar_yield_kg), 2)} kg biochar)"
        sources.append(label)
        analysis_items.append({
            "id": a.id,
            "created_at": a.created_at,
            "crop": a.crop,
            "detected_crop_variety": a.detected_crop_variety,
            "area_m2": round(float(a.area_m2), 2),
            "scr_pct": round(float(a.scr) * 100.0, 1),
            "moisture_pct": round(float(a.moisture_content) * 100.0, 1),
            "lcr": round(float(a.lcr), 2),
            "dry_mass_kg": round(float(a.dry_mass_kg), 2),
            "biochar_yield_kg": round(float(a.biochar_yield_kg), 2),
            "n_offset_pct": round(float(a.n_offset_pct), 1),
            "p_offset_pct": round(float(a.p_offset_pct), 1),
            "high_cn_flag": bool(a.high_cn_flag),
        })

    if active_analysis:
        sources.append("Active Field Scan Context (session)")

    ctx = {
        "farmer_profile": {
            "id": uid,
            "name": user.get("name"),
            "region": user.get("region"),
            "preferred_crop": user.get("preferred_crop"),
            "organization": user.get("organization"),
        },
        "registered_fields": field_items,
        "recent_analyses": analysis_items,
        "recent_biomass_estimates": [
            {
                "id": b.id,
                "crop_type": b.crop_type,
                "field_area_ha": b.field_area_ha,
                "collectable_dry_t": b.collectable_dry_t,
            }
            for b in biomass_runs
        ],
        "recent_carbon_assessments": [
            {
                "id": c.id,
                "crop_type": c.crop_type,
                "dry_biomass_kg": c.dry_biomass_kg,
                "stored_co2e_kg": c.stored_co2e_kg,
                "net_avoided_co2e_kg": c.net_avoided_co2e_kg,
            }
            for c in carbon_runs
        ],
        "recent_pyrolysis_simulations": [
            {
                "id": s.id,
                "name": s.name,
                "feedstock_type": s.feedstock_type,
                "temperature_c": s.temperature_c,
                "predicted_yield_pct": s.predicted_yield_pct,
                "predicted_biochar_kg": s.predicted_biochar_kg,
            }
            for s in sims
        ],
        "recent_quality_logs": [
            {
                "id": q.id,
                "feedstock_type": q.feedstock_type,
                "temperature_c": q.temperature_c,
                "source_type": q.source_type,
                "ph": q.ph,
                "fixed_carbon_pct": q.fixed_carbon_pct,
            }
            for q in quals
        ],
        "active_session_scan": active_analysis,
        "platform_agronomic_constants": {
            "high_cn_lcr_threshold": LCR_THRESHOLD,
            "biochar_carbon_fraction": BIOCHAR_CARBON_FRACTION,
            "biochar_permanence_factor_100yr": STABLE_CARBON_FRACTION,
            "note": "All image-based SCR, moisture, LCR, and biochar figures are screening estimates, not lab tests.",
        },
    }
    return ctx, sources


def _offline_chat_fallback(language: str, reason: str) -> dict[str, Any]:
    lang_key = (language or "auto").strip().lower()
    if lang_key in ("hi", "hindi"):
        reply = (
            f"क्षमा करें, अभी लाइव AI सेवा उपलब्ध नहीं है ({reason})। "
            "गलत जानकारी से बचने के लिए मैं बिना सत्यापित डेटा के अनुमानित सलाह नहीं दे रहा हूँ। "
            "कृपया थोड़ी देर बाद पुनः प्रयास करें या अपने Field Analyzer / Soil Test रिकॉर्ड जांचें।"
        )
        lang_name = "Hindi"
    elif lang_key in ("pa", "punjabi"):
        reply = (
            f"ਮਾਫ਼ ਕਰਨਾ, ਇਸ ਵੇਲੇ ਲਾਈਵ AI ਸੇਵਾ ਉਪਲਬਧ ਨਹੀਂ ਹੈ ({reason})। "
            "ਗਲਤ ਜਾਣਕਾਰੀ ਤੋਂ ਬਚਣ ਲਈ ਮੈਂ ਅੰਦਾਜ਼ੇ ਨਾਲ ਜਵਾਬ ਨਹੀਂ ਦੇ ਰਿਹਾ। ਕਿਰਪਾ ਕਰਕੇ ਥੋੜ੍ਹੀ ਦੇਰ ਬਾਅਦ ਦੁਬਾਰਾ ਕੋਸ਼ਿਸ਼ ਕਰੋ।"
        )
        lang_name = "Punjabi"
    else:
        reply = (
            f"Live AI advisor is temporarily unavailable ({reason}). "
            "To avoid guessing or hallucinating unverified advice, please retry in a moment or inspect your saved Field Analyzer, Carbon, and Simulator dashboards."
        )
        lang_name = SUPPORTED_LANGUAGES.get(lang_key, "English")

    return {
        "reply": reply,
        "detected_language": lang_name,
        "confidence_tier": "insufficient_data",
        "grounded_facts_used": [],
        "missing_data_or_caveats": [reason],
        "follow_up_questions": [],
        "ai_generated": False,
        "model_used": "offline",
    }


def generate_farmer_chat_reply(
    *,
    message: str,
    db: Session,
    user: dict,
    history_turns: Optional[list[dict[str, str]]] = None,
    language: str = "auto",
    active_analysis: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Generate a strictly grounded, multilingual response for the authenticated farmer."""
    lang_code = (language or "auto").strip().lower()
    lang_desc = SUPPORTED_LANGUAGES.get(lang_code, language)

    context_dict, available_sources = build_farmer_grounding_context(db, user, active_analysis=active_analysis)
    context_json = json.dumps(context_dict, ensure_ascii=False, default=str)

    # Keep history bounded cleanly to last 6 turns (user + assistant) to respect token limits
    compact_history: list[dict[str, str]] = []
    for t in (history_turns or [])[-6:]:
        role = t.get("role")
        content = str(t.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            compact_history.append({"role": role, "content": content[:1200]})

    prompt = (
        f"TARGET LANGUAGE SETTING: {lang_desc}\n\n"
        f"VERIFIED_FARMER_DATA:\n{context_json}\n\n"
        f"FARMER MESSAGE (reply briefly in 2-4 friendly plain sentences directly answering this):\n{message.strip()}"
    )

    try:
        raw_text, model_used = generate_groq_content(
            prompt,
            temperature=0.25,
            system_instruction=CHAT_SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            timeout_ms=25000,
            max_tokens=480,
            history_messages=compact_history,
        )
        parsed = extract_json_object(raw_text)
        if not parsed or not str(parsed.get("reply") or "").strip():
            clean_text = _clean_reply_text(raw_text)
            if not clean_text:
                raise GroqUnavailableError("Groq returned empty chatbot response.")
            return {
                "reply": clean_text,
                "detected_language": lang_desc if lang_code != "auto" else "Detected",
                "confidence_tier": "grounded_in_farm_records" if available_sources else "general_agronomic_guidance",
                "grounded_facts_used": available_sources[:3],
                "missing_data_or_caveats": ["Verify site-specific soil NPK, pH, and local KVK guidance."],
                "follow_up_questions": [],
                "ai_generated": True,
                "model_used": model_used,
            }

        allowed_tiers = {"grounded_in_farm_records", "general_agronomic_guidance", "insufficient_data", "out_of_scope"}
        tier = str(parsed.get("confidence_tier") or "").strip()
        if tier not in allowed_tiers:
            tier = "grounded_in_farm_records" if available_sources else "general_agronomic_guidance"

        facts_raw = parsed.get("grounded_facts_used")
        facts = [str(x).strip() for x in facts_raw if str(x).strip()] if isinstance(facts_raw, list) else []
        # Prevent hallucinated DB citations if this farmer actually has zero saved records
        has_any_personal_data = bool(available_sources or context_dict.get("farmer_profile", {}).get("region") or context_dict.get("farmer_profile", {}).get("preferred_crop"))
        if not has_any_personal_data:
            facts = []
            if tier == "grounded_in_farm_records":
                tier = "general_agronomic_guidance"

        caveats_raw = parsed.get("missing_data_or_caveats")
        caveats = [str(x).strip() for x in caveats_raw if str(x).strip()] if isinstance(caveats_raw, list) else []

        followups_raw = parsed.get("follow_up_questions")
        followups = [str(x).strip() for x in followups_raw if str(x).strip()][:3] if isinstance(followups_raw, list) else []

        return {
            "reply": _clean_reply_text(str(parsed["reply"])),
            "detected_language": str(parsed.get("detected_language") or "Auto").strip(),
            "confidence_tier": tier,
            "grounded_facts_used": facts[:4],
            "missing_data_or_caveats": caveats[:2],
            "follow_up_questions": followups[:2],
            "ai_generated": True,
            "model_used": model_used,
        }
    except GroqUnavailableError as exc:
        logger.warning("Farmer chatbot offline: %s", exc)
        return _offline_chat_fallback(language, str(exc))
