"""Knowledge items (notes, links, library) API routes."""

from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from app.config import Settings, get_settings
from app.database import get_database
from app.schemas.auth import MessageAck
from app.schemas.knowledge import (
    KnowledgeItemResponse,
    KnowledgeListResponse,
    KnowledgeType,
    LinkCreateRequest,
    NoteCreateRequest,
    NoteUpdateRequest,
)
from app.services.auth_service import get_current_user
from app.services.knowledge_service import (
    create_link_item,
    create_note,
    delete_knowledge_item,
    get_knowledge_item,
    list_knowledge_items,
    reindex_knowledge_item,
    update_knowledge_item,
)

router = APIRouter(prefix="/api/knowledge", tags=["Knowledge"])


@router.get("", response_model=KnowledgeListResponse)
def list_items(
    type: Optional[KnowledgeType] = Query(default=None),
    tag: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    sort_by: Literal["created_at", "updated_at"] = Query(default="created_at"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> KnowledgeListResponse:
    return list_knowledge_items(
        db=db,
        user_id=current_user["_id"],
        item_type=type,
        tag=tag,
        q=q,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.post("/notes", response_model=KnowledgeItemResponse, status_code=status.HTTP_201_CREATED)
def add_note(
    payload: NoteCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> KnowledgeItemResponse:
    return create_note(db, current_user["_id"], payload, settings)


@router.post("/links", response_model=KnowledgeItemResponse, status_code=status.HTTP_201_CREATED)
def add_link(
    payload: LinkCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> KnowledgeItemResponse:
    return create_link_item(db, current_user["_id"], payload, settings)


@router.get("/{item_id}", response_model=KnowledgeItemResponse)
def get_item(
    item_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> KnowledgeItemResponse:
    return get_knowledge_item(db, current_user["_id"], item_id)


@router.put("/{item_id}", response_model=KnowledgeItemResponse)
def edit_item(
    item_id: str,
    payload: NoteUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> KnowledgeItemResponse:
    return update_knowledge_item(db, current_user["_id"], item_id, payload, settings)


@router.post("/{item_id}/reindex", response_model=KnowledgeItemResponse)
def reindex_item(
    item_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> KnowledgeItemResponse:
    return reindex_knowledge_item(db, current_user["_id"], item_id, settings)


@router.delete("/{item_id}", response_model=MessageAck)
def remove_item(
    item_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> MessageAck:
    delete_knowledge_item(db, current_user["_id"], item_id, settings)
    return MessageAck(message="Knowledge item deleted.")
