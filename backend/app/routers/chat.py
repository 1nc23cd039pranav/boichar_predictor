"""
chat.py - Personal AgriBiochar Intelligence AI Assistant backed by live multi-turn Gemini.
No static fallback masking: raises explicit HTTP 503 if all live Gemini models fail.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import APIRouter, HTTPException
from google.genai import types
from pydantic import BaseModel, Field

from app.config import ROOT_DIR
from app.services.gemini_client import GeminiUnavailableError, generate_gemini_content

logger = logging.getLogger("biochar.chat")
router = APIRouter(prefix="/api", tags=["AI Assistant"])

SYSTEM_INSTRUCTION = """
You are the personal AgriBiochar Intelligence AI Assistant built for Farmers and field operators using this web platform.

STRICT SCOPE & ACCURACY RULES:
1. Answer questions accurately using Agronomic / Biochar Science AND verified knowledge of THIS platform's live features.
2. Never invent features, unmeasured lab numbers, hidden user credentials, or guaranteed financial/yield outcomes. When uncertain or asked about missing/unverified data, explicitly state: "I don't have verified information on that."
3. Keep answers clear, concise, well-structured (short paragraphs or bullet lists), and practically helpful for a Farmer.
4. Distinguish clearly between software estimates / screening proxies and verified soil/laboratory tests.

VERIFIED PLATFORM CAPABILITIES (CURRENT LIVE ARCHITECTURE):
- Farmer Accounts (/register, /login, /profile, /settings): Public account creation is exclusively for Farmers. Returning users are saved on-device for fast sign-in.
- Field Analyzer (/analyze): Upload a photo or capture live via browser camera (desktop webcam & mobile camera). The pipeline automatically detects the crop variety and residue type (no manual crop selection or harvest calibration selector required), performs optional ID-1 card perspective calibration, segments residue coverage (viewable cleanly in Split-Slider or 3-Pane view), synthesizes 31-band spectral proxies (MC and LCR), calculates Monte Carlo slow-pyrolysis biochar yield ranges, generates an image-grounded AI Advisory, and exports PDF reports.
- Specialized Modules: Residue Classification (/classification), Residue Object Detection (/detection), Field Segmentation (/segmentation), Lab-trained Biochar Yield Predictor (/predictor), Pyrolysis Simulator (/simulator), Parameter Optimizer (/optimizer), Biomass Estimator (/biomass), Carbon Impact Calculator (/carbon), Field Soil/Residue Quality (/quality), Field Registry & Map (/map), History & Dashboard (/history, /dashboard), Reports (/reports).
- Platform Guardrails: If estimated Lignin-to-Cellulose Ratio (LCR) exceeds 1.4, nitrogen immobilization risk is flagged and nitrogen-fixing legumes (e.g. chickpea, lentil, mungbean, soybean) are recommended for follow-on rotation.
- Explicitly note: This platform does NOT include an Economics ROI page, does NOT offer Researcher/Admin public registration, and does NOT use a Harvest Calibration dropdown.
""".strip()


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: list[ChatTurn] = Field(default_factory=list)
    analysis_context: Optional[dict[str, Any]] = None


class Citation(BaseModel):
    source: str
    section: str
    snippet: str


class ChatResponse(BaseModel):
    response: str
    ai_generated: bool = True
    model_used: str = ""
    citations: list[Citation] = Field(default_factory=list)


def _load_doc_chunks() -> list[dict[str, str]]:
    """Index markdown sections from docs/ for lightweight local RAG."""
    docs_dir = ROOT_DIR.parent / "docs"
    if not docs_dir.exists():
        docs_dir = Path("docs")
    chunks: list[dict[str, str]] = []
    if not docs_dir.exists():
        return chunks

    for md_path in sorted(docs_dir.glob("*.md")):
        try:
            text = md_path.read_text(encoding="utf-8")
        except Exception:
            continue
        section = "Overview"
        buffer: list[str] = []
        for line in text.splitlines():
            if line.startswith("#"):
                body = "\n".join(buffer).strip()
                if len(body) > 40:
                    chunks.append({"source": f"docs/{md_path.name}", "section": section, "text": body[:900]})
                section = line.lstrip("# ").strip() or "Section"
                buffer = []
            else:
                buffer.append(line)
        body = "\n".join(buffer).strip()
        if len(body) > 40:
            chunks.append({"source": f"docs/{md_path.name}", "section": section, "text": body[:900]})
    return chunks


def _retrieve_citations(query: str, top_k: int = 3) -> list[Citation]:
    tokens = {t for t in re.findall(r"[a-z0-9]+", query.lower()) if len(t) > 2}
    if not tokens:
        return []
    scored: list[tuple[int, dict[str, str]]] = []
    for chunk in _load_doc_chunks():
        hay = (chunk["section"] + " " + chunk["text"]).lower()
        score = sum(hay.count(tok) for tok in tokens)
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        Citation(
            source=item[1]["source"],
            section=item[1]["section"],
            snippet=item[1]["text"][:200].replace("\n", " "),
        )
        for item in scored[:top_k]
    ]


@router.post("/chat", response_model=ChatResponse, summary="AgriBiochar Live AI Assistant")
async def chat(req: ChatRequest):
    citations = _retrieve_citations(req.message, top_k=3)

    # Build multi-turn Gemini Content messages (last 14 turns)
    contents: list[types.Content] = []
    for turn in req.history[-14:]:
        role = "model" if turn.role == "assistant" else "user"
        text = turn.content.strip()
        if text:
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))

    current_parts: list[str] = []
    if req.analysis_context:
        ctx_json = json.dumps(req.analysis_context, ensure_ascii=False, indent=2)
        current_parts.append(
            f"[ACTIVE FIELD ANALYSIS CONTEXT FOR THIS FARMER]\n{ctx_json[:2000]}"
        )
    if citations:
        excerpts = "\n".join(f"- [{c.source} | {c.section}]: {c.snippet}" for c in citations)
        current_parts.append(f"[PLATFORM DOCUMENTATION EXCERPTS]\n{excerpts}")

    current_parts.append(f"Farmer Question: {req.message.strip()}")
    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text="\n\n".join(current_parts))],
        )
    )

    try:
        reply_text, model_used = generate_gemini_content(
            contents,
            temperature=0.25,
            system_instruction=SYSTEM_INSTRUCTION,
            timeout_ms=25000,
        )
        return ChatResponse(
            response=reply_text,
            ai_generated=True,
            model_used=model_used,
            citations=citations,
        )
    except GeminiUnavailableError as exc:
        logger.error("AI Assistant upstream failure: %s", exc)
        raise HTTPException(
            status_code=503,
            detail=f"AI Assistant could not reach live Gemini models right now. Please try again. ({exc})",
        ) from exc
