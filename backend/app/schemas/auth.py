"""Authentication and user schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class UserPreferences(BaseModel):
    default_search_mode: Literal["hybrid", "keyword"] = "hybrid"
    compact_library: bool = False


class UserRegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    name: str
    email: EmailStr
    preferences: UserPreferences = Field(default_factory=UserPreferences)
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class MessageAck(BaseModel):
    message: str
    detail: Optional[str] = None
