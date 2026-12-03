"""Settings and system capability schemas."""

from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.auth import UserPreferences, UserResponse


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    preferences: Optional[UserPreferences] = None


class AIConfigStatus(BaseModel):
    nvidia_configured: bool
    chat_model: str
    embedding_model: str
    embedding_dimensions: int
    vector_search_available: bool
    vector_search_reason: Optional[str] = None
    database_connected: bool


class SettingsOverviewResponse(BaseModel):
    user: UserResponse
    ai_status: AIConfigStatus
    connected_providers: List[str]
