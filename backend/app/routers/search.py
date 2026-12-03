"""Semantic and hybrid search API route."""

from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.config import Settings, get_settings
from app.database import get_database
from app.schemas.search import SearchResponse
from app.services.auth_service import get_current_user
from app.services.search_service import search_knowledge

router = APIRouter(prefix="/api/search", tags=["Search"])


@router.get("", response_model=SearchResponse)
def search(
    q: str = Query(min_length=1, max_length=500),
    mode: Literal["hybrid", "vector", "keyword"] = Query(default="hybrid"),
    type: Optional[str] = Query(default=None),
    limit: int = Query(default=10, ge=1, le=30),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> SearchResponse:
    return search_knowledge(
        db=db,
        user_id=current_user["_id"],
        query=q,
        settings=settings,
        mode=mode,
        item_type=type,
        limit=limit,
    )
