"""Authentication API routes."""

from typing import Any

from fastapi import APIRouter, Depends, Request
from pymongo.database import Database

from app.config import Settings, get_settings
from app.database import get_database
from app.schemas.auth import (
    MessageAck,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.auth_service import (
    authenticate_user,
    get_current_user,
    register_user,
    serialize_user,
)
from app.utils.rate_limit import auth_rate_limiter

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(
    payload: UserRegisterRequest,
    request: Request,
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    client_host = request.client.host if request.client else "unknown"
    auth_rate_limiter.check(f"register:{client_host}")
    return register_user(db, payload, settings)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: UserLoginRequest,
    request: Request,
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    client_host = request.client.host if request.client else "unknown"
    auth_rate_limiter.check(f"login:{client_host}")
    return authenticate_user(db, payload, settings)


@router.post("/logout", response_model=MessageAck)
def logout(current_user: dict[str, Any] = Depends(get_current_user)) -> MessageAck:
    return MessageAck(message="Logged out successfully.")


@router.get("/me", response_model=UserResponse)
def me(current_user: dict[str, Any] = Depends(get_current_user)) -> UserResponse:
    return serialize_user(current_user)
