from sqlalchemy import select
from sqlalchemy.orm import Session
from uuid import UUID

from app.models.conversation import Conversation, Message

MAX_CONTEXT_TURNS = 10


def build_conversation_context(db: Session, conversation_id: UUID, limit: int = MAX_CONTEXT_TURNS) -> dict:
    """Return bounded app-owned context; never include transient Places content."""
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        return {"summary": None, "turns": []}
    rows = db.scalars(
        select(Message).where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc()).limit(max(1, min(limit, MAX_CONTEXT_TURNS)))
    ).all()
    turns = []
    for row in reversed(rows):
        content = row.content or {}
        if content.get("type") in {"place_search", "plan_request"}:
            turns.append({"role": row.role, "type": content["type"], "criteria": content.get("criteria", {}), "message": content.get("message")})
        elif content.get("text"):
            turns.append({"role": row.role, "type": "text", "text": content["text"]})
    return {"summary": conversation.summary, "turns": turns}
