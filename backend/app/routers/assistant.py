"""AI Assistant and RAG conversation API routes."""

from typing import Any

from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from app.config import Settings, get_settings
from app.database import get_database
from app.schemas.assistant import AskRequest, AskResponse, ConversationDetail, ConversationSummary
from app.schemas.auth import MessageAck
from app.services.ai_service import (
    ask_assistant,
    delete_conversation,
    get_conversation,
    list_conversations,
)
from app.services.auth_service import get_current_user
from app.utils.rate_limit import ai_rate_limiter

router = APIRouter(prefix="/api/assistant", tags=["AI Assistant"])


@router.post("/ask", response_model=AskResponse)
def ask(
    payload: AskRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> AskResponse:
    ai_rate_limiter.check(f"ask:{current_user['_id']}")
    return ask_assistant(
        db=db,
        user_id=current_user["_id"],
        question=payload.question,
        settings=settings,
        conversation_id_str=payload.conversation_id,
    )


@router.get("/conversations", response_model=list[ConversationSummary])
def conversations(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> list[ConversationSummary]:
    return list_conversations(db, current_user["_id"])


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def conversation_detail(
    conversation_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> ConversationDetail:
    return get_conversation(db, current_user["_id"], conversation_id)


@router.delete("/conversations/{conversation_id}", response_model=MessageAck, status_code=status.HTTP_200_OK)
def remove_conversation(
    conversation_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> MessageAck:
    delete_conversation(db, current_user["_id"], conversation_id)
    return MessageAck(message="Conversation deleted.")
