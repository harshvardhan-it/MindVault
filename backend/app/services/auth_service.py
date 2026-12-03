"""User registration, authentication, and FastAPI auth dependency."""

from datetime import datetime, timezone
from typing import Any

import jwt
from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.config import Settings, get_settings
from app.database import USERS_COL, get_database
from app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserPreferences,
    UserRegisterRequest,
    UserResponse,
)
from app.utils.security import create_access_token, decode_access_token, hash_password, verify_password

bearer_scheme = HTTPBearer(auto_error=False)


def serialize_user(user_doc: dict[str, Any]) -> UserResponse:
    prefs_raw = user_doc.get("preferences") or {}
    return UserResponse(
        id=str(user_doc["_id"]),
        name=user_doc["name"],
        email=user_doc["email"],
        preferences=UserPreferences(**prefs_raw),
        created_at=user_doc["created_at"],
    )


def register_user(db: Database, payload: UserRegisterRequest, settings: Settings) -> TokenResponse:
    email_normalized = payload.email.strip().lower()
    now = datetime.now(timezone.utc)
    doc = {
        "name": payload.name.strip(),
        "email": email_normalized,
        "password_hash": hash_password(payload.password),
        "preferences": UserPreferences().model_dump(),
        "created_at": now,
        "updated_at": now,
    }
    if db[USERS_COL].find_one({"email": email_normalized}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    try:
        res = db[USERS_COL].insert_one(doc)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    doc["_id"] = res.inserted_id
    token = create_access_token(str(res.inserted_id), email_normalized, settings=settings)
    return TokenResponse(access_token=token, user=serialize_user(doc))


def authenticate_user(db: Database, payload: UserLoginRequest, settings: Settings) -> TokenResponse:
    email_normalized = payload.email.strip().lower()
    user_doc = db[USERS_COL].find_one({"email": email_normalized})
    if not user_doc or not verify_password(payload.password, user_doc.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(str(user_doc["_id"]), email_normalized, settings=settings)
    return TokenResponse(access_token=token, user=serialize_user(user_doc))


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    try:
        payload = decode_access_token(credentials.credentials, settings=settings)
        user_id_str = payload.get("sub")
        if not user_id_str or not ObjectId.is_valid(user_id_str):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
            )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc

    user_doc = db[USERS_COL].find_one({"_id": ObjectId(user_id_str)})
    if not user_doc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )
    return user_doc
