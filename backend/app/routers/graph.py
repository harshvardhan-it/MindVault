"""Knowledge Graph API routes."""

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.database import get_database
from app.schemas.graph import GraphResponse, RelationshipType
from app.services.auth_service import get_current_user
from app.services.graph_service import get_user_graph, rebuild_user_graph

router = APIRouter(prefix="/api/graph", tags=["Knowledge Graph"])


@router.get("", response_model=GraphResponse)
def read_graph(
    relationship_type: Optional[RelationshipType] = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> GraphResponse:
    return get_user_graph(db, current_user["_id"], relationship_type=relationship_type)


@router.post("/rebuild", response_model=GraphResponse)
def rebuild_graph(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> GraphResponse:
    return rebuild_user_graph(db, current_user["_id"])
