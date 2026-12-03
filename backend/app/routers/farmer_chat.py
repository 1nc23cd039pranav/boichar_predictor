"""
farmer_chat.py - Authenticated personal, multilingual, database-grounded chatbot router.
Each farmer's conversation history and farm grounding context are strictly isolated by user_id.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db, init_db
from app.db.models import AuditLogEntry, ChatConversation
from app.routers.auth import require_current_user
from app.services.farmer_chatbot import (
    SUPPORTED_LANGUAGES,
    build_farmer_grounding_context,
    generate_farmer_chat_reply,
)

router = APIRouter(prefix="/api/farmer-chat", tags=["Farmer Chatbot"])


class FarmerChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2500, description="Farmer question in any supported language")
    conversation_id: Optional[int] = Field(None, description="Existing thread ID owned by this farmer")
    language: str = Field("auto", max_length=32, description="Preferred reply language code or 'auto'")
    active_analysis: Optional[dict[str, Any]] = Field(None, description="Optional active analysis telemetry from UI")


def _parse_messages(raw_json: str) -> list[dict[str, Any]]:
    try:
        loaded = json.loads(raw_json or "[]")
        return loaded if isinstance(loaded, list) else []
    except json.JSONDecodeError:
        return []


def _enforce_farmer_access(user: dict) -> None:
    if user.get("role") == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Personal Farm Chat is restricted to Farmer accounts.",
        )


@router.get("/context-summary", summary="Inspect the authenticated farmer's personal grounding snapshot")
def get_farmer_chat_context_summary(
    user: dict = Depends(require_current_user),
    db: Session = Depends(get_db),
):
    _enforce_farmer_access(user)
    init_db()
    ctx, _sources = build_farmer_grounding_context(db, user)
    return {
        "farmer": ctx["farmer_profile"],
        "counts": {
            "fields": len(ctx["registered_fields"]),
            "analyses": len(ctx["recent_analyses"]),
            "biomass": len(ctx["recent_biomass_estimates"]),
            "carbon": len(ctx["recent_carbon_assessments"]),
            "simulations": len(ctx["recent_pyrolysis_simulations"]),
            "quality": len(ctx["recent_quality_logs"]),
        },
        "fields_preview": ctx["registered_fields"][:4],
        "latest_analysis": ctx["recent_analyses"][0] if ctx["recent_analyses"] else None,
        "supported_languages": [
            {"code": code, "label": label} for code, label in SUPPORTED_LANGUAGES.items()
        ],
    }


@router.get("/conversations", summary="List persistent Farm Chat threads owned by this farmer")
def list_conversations(
    user: dict = Depends(require_current_user),
    db: Session = Depends(get_db),
):
    _enforce_farmer_access(user)
    init_db()
    rows = (
        db.query(ChatConversation)
        .filter(ChatConversation.user_id == user["id"])
        .order_by(ChatConversation.id.desc())
        .limit(40)
        .all()
    )
    items = []
    for r in rows:
        msgs = _parse_messages(r.messages_json)
        items.append({
            "id": r.id,
            "title": r.title,
            "message_count": len(msgs),
            "last_message_preview": str(msgs[-1].get("content", ""))[:110] if msgs else "",
            "created_at": r.created_at.isoformat(),
        })
    return {"conversations": items}


@router.get("/conversations/{conv_id}", summary="Load one Farm Chat conversation thread")
def get_conversation(
    conv_id: int,
    user: dict = Depends(require_current_user),
    db: Session = Depends(get_db),
):
    _enforce_farmer_access(user)
    init_db()
    rec = db.query(ChatConversation).filter(ChatConversation.id == conv_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if rec.user_id != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized to access another farmer's conversation.")
    return {
        "id": rec.id,
        "title": rec.title,
        "messages": _parse_messages(rec.messages_json),
        "created_at": rec.created_at.isoformat(),
    }


@router.delete("/conversations/{conv_id}", summary="Delete a Farm Chat conversation thread")
def delete_conversation(
    conv_id: int,
    user: dict = Depends(require_current_user),
    db: Session = Depends(get_db),
):
    _enforce_farmer_access(user)
    init_db()
    rec = db.query(ChatConversation).filter(ChatConversation.id == conv_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if rec.user_id != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized to delete another farmer's conversation.")
    db.delete(rec)
    db.add(
        AuditLogEntry(
            user_id=user["id"],
            action="farmer_chat_delete",
            resource_type="chat_conversation",
            resource_id=str(conv_id),
            detail=f"Farmer deleted chat thread '{rec.title}'",
        )
    )
    db.commit()
    return {"status": "deleted", "id": conv_id}


@router.post("", summary="Ask personal multilingual Farm Chat grounded in this farmer's records")
def send_farmer_chat_message(
    body: FarmerChatRequest,
    user: dict = Depends(require_current_user),
    db: Session = Depends(get_db),
):
    _enforce_farmer_access(user)
    init_db()

    conv: Optional[ChatConversation] = None
    messages: list[dict[str, Any]] = []
    if body.conversation_id is not None:
        conv = db.query(ChatConversation).filter(ChatConversation.id == body.conversation_id).first()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation thread not found.")
        if conv.user_id != user["id"]:
            raise HTTPException(status_code=403, detail="Not authorized to post to another farmer's conversation.")
        messages = _parse_messages(conv.messages_json)

    history_turns = [
        {"role": str(m.get("role")), "content": str(m.get("content", ""))}
        for m in messages
        if m.get("role") in ("user", "assistant")
    ]

    result = generate_farmer_chat_reply(
        message=body.message,
        db=db,
        user=user,
        history_turns=history_turns,
        language=body.language,
        active_analysis=body.active_analysis,
    )

    clean_q = body.message.strip()
    user_entry = {"role": "user", "content": clean_q, "language": body.language}
    assistant_entry = {
        "role": "assistant",
        "content": result["reply"],
        "detected_language": result["detected_language"],
        "confidence_tier": result["confidence_tier"],
        "grounded_facts_used": result["grounded_facts_used"],
        "missing_data_or_caveats": result["missing_data_or_caveats"],
        "follow_up_questions": result["follow_up_questions"],
        "ai_generated": result["ai_generated"],
        "model_used": result["model_used"],
    }
    messages.extend([user_entry, assistant_entry])

    if conv is None:
        title = (clean_q[:72] + "...") if len(clean_q) > 75 else clean_q
        conv = ChatConversation(
            user_id=user["id"],
            title=title or "Farm Consultation",
            messages_json=json.dumps(messages, ensure_ascii=False),
        )
        db.add(conv)
        db.flush()
    else:
        conv.messages_json = json.dumps(messages, ensure_ascii=False)

    db.commit()
    db.refresh(conv)

    return {
        "conversation_id": conv.id,
        "title": conv.title,
        "messages": messages,
        **result,
    }
