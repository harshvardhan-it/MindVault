"""AI Assistant and RAG conversation schemas."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class SourceReference(BaseModel):
    knowledge_item_id: str
    title: str
    type: str
    excerpt: str
    score: float


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    conversation_id: Optional[str] = None


class MessageResponse(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    sources: List[SourceReference] = Field(default_factory=list)
    created_at: datetime


class AskResponse(BaseModel):
    conversation_id: str
    title: str
    answer: str
    sources: List[SourceReference]
    grounded: bool
    search_mode: str
    notice: Optional[str] = None


class ConversationSummary(BaseModel):
    id: str
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class ConversationDetail(BaseModel):
    id: str
    title: str
    messages: List[MessageResponse]
    created_at: datetime
    updated_at: datetime
