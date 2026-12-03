"""Settings and AI/database capability status routes."""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.config import Settings, get_settings
from app.database import INTEGRATIONS_COL, USERS_COL, db_manager, get_database
from app.schemas.auth import UserResponse
from app.schemas.settings import AIConfigStatus, ProfileUpdateRequest, SettingsOverviewResponse
from app.services.auth_service import get_current_user, serialize_user

router = APIRouter(prefix="/api/settings", tags=["Settings"])


@router.get("", response_model=SettingsOverviewResponse)
def get_settings_overview(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> SettingsOverviewResponse:
    vector_info = db_manager.check_vector_search_available(settings.mongodb_vector_index_name)
    connected = [
        doc["provider"]
        for doc in db[INTEGRATIONS_COL].find(
            {"user_id": current_user["_id"], "connection_status": "connected"},
            {"provider": 1},
        )
    ]

    return SettingsOverviewResponse(
        user=serialize_user(current_user),
        ai_status=AIConfigStatus(
            nvidia_configured=settings.nvidia_configured,
            chat_model=settings.nvidia_chat_model,
            embedding_model=settings.nvidia_embedding_model,
            embedding_dimensions=settings.nvidia_embedding_dimensions,
            vector_search_available=bool(vector_info.get("available")),
            vector_search_reason=vector_info.get("reason"),
            database_connected=db_manager.is_connected(),
        ),
        connected_providers=connected,
    )


@router.patch("/profile", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> UserResponse:
    updates: dict[str, Any] = {"updated_at": datetime.now(timezone.utc)}
    if payload.name is not None:
        updates["name"] = payload.name.strip()
    if payload.preferences is not None:
        updates["preferences"] = payload.preferences.model_dump()

    db[USERS_COL].update_one({"_id": current_user["_id"]}, {"$set": updates})
    refreshed = db[USERS_COL].find_one({"_id": current_user["_id"]})
    assert refreshed is not None
    return serialize_user(refreshed)
