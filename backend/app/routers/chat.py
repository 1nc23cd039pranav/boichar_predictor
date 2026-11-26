"""
chat.py - AI agricultural assistant with local documentation RAG + google-genai SDK.
"""
from __future__ import annotations

import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.config import GEMINI_API_KEY, GEMINI_MODEL, ROOT_DIR

logger = logging.getLogger("chat")
router = APIRouter(prefix="/api", tags=["Assistant"])

SYSTEM_PROMPT = """You are AgriBiochar AI, an agricultural decision-support assistant.
Rely strictly on the provided retrieved documentation context and established biochar science.
Clearly label all estimates vs. laboratory measurements. Never fabricate model accuracy, citations, or lab values."""


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[ChatMessage]] = None


class Citation(BaseModel):
    source: str
    section: str
    snippet: str


class ChatResponse(BaseModel):
    response: str
    ai_generated: bool = False
    citations: List[Citation] = []


@lru_cache(maxsize=1)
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


def _fallback(text: str, citations: list[Citation]) -> str:
    t = text.lower()
    if "biochar" in t and ("make" in t or "produce" in t or "production" in t or "what is" in t):
        base = "Biochar is carbon-rich material produced by heating biomass under low-oxygen conditions (pyrolysis, ~400–650 °C). In this platform, yield is estimated via dry mass, moisture, LCR, kiln scenario, and Monte Carlo uncertainty."
    elif "rice" in t:
        base = "Rice straw carries a screening RPR near ~1.4 with elevated silica/ash; rice husk has a ~0.23 RPR and lower harvest moisture. Exact yields depend on pyrolysis temperature and kiln efficiency."
    elif "wheat" in t:
        base = "Wheat straw uses an IPCC/FAO screening RPR near ~1.3 and ~65 kg/m³ loose bulk density in the estimation pipeline."
    elif "carbon" in t or "co2" in t or "climate" in t:
        base = "Pyrolysis can reduce open-burning emissions (CO₂e, PM2.5, black carbon) while sequestering stable biochar carbon. Carbon outputs shown here are screening calculations, not certified MRV credits."
    elif "lcr" in t or "lignin" in t or "legume" in t:
        base = "When Lignin-to-Cellulose Ratio (LCR) exceeds 1.4, soil microbial nitrogen immobilisation risk rises; the advisory rule deterministically flags nitrogen-fixing legume rotation."
    else:
        base = "I can help explain biochar pyrolysis, crop residue RPR estimates, spectral proxies (680 nm & 970 nm interp.), carbon screening, and limitations in the platform documentation."

    if citations:
        refs = ", ".join(f"{c.source} ({c.section})" for c in citations)
        return f"{base}\n\nReferences: {refs}"
    return base


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    citations = _retrieve_citations(req.message)
    if not GEMINI_API_KEY:
        return ChatResponse(response=_fallback(req.message, citations), ai_generated=False, citations=citations)

    context_block = "\n".join(
        f"[{c.source} § {c.section}]: {c.snippet}" for c in citations
    )
    history_block = "\n".join(
        f"{m.role}: {m.content}" for m in (req.history or [])[-6:]
    )
    prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        f"Retrieved Context:\n{context_block or 'None matched'}\n\n"
        f"Recent History:\n{history_block or 'None'}\n\n"
        f"User Question: {req.message}"
    )

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=10000))
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        text = (response.text or "").strip()
        if text:
            return ChatResponse(response=text, ai_generated=True, citations=citations)
    except Exception as exc:
        logger.warning("Gemini chat fallback triggered: %s", exc)

    return ChatResponse(response=_fallback(req.message, citations), ai_generated=False, citations=citations)
