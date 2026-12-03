"""Semantic and keyword search schemas."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

SearchMode = Literal["hybrid_vector", "vector_only", "keyword_fallback", "unavailable"]


class SearchHit(BaseModel):
    knowledge_item_id: str
    title: str
    type: str
    tags: List[str]
    excerpt: str
    score: float
    matched_by: Literal["hybrid", "vector", "keyword"]
    created_at: datetime


class SearchResponse(BaseModel):
    query: str
    search_mode: SearchMode
    vector_search_available: bool
    nvidia_embeddings_available: bool
    notice: Optional[str] = None
    results: List[SearchHit]
