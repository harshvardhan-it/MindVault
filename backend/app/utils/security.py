"""Password hashing, JWT lifecycle, and symmetric OAuth token encryption."""

import base64
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.config import Settings, get_settings


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(
    subject: str,
    email: str,
    settings: Optional[Settings] = None,
    expires_minutes: Optional[int] = None,
) -> str:
    """Create a signed HS256 JWT access token."""
    cfg = settings or get_settings()
    ttl = expires_minutes if expires_minutes is not None else cfg.jwt_expire_minutes
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
    }
    return jwt.encode(payload, cfg.jwt_secret_key, algorithm=cfg.jwt_algorithm)


def decode_access_token(token: str, settings: Optional[Settings] = None) -> dict[str, Any]:
    """Decode and validate an HS256 JWT token."""
    cfg = settings or get_settings()
    return jwt.decode(token, cfg.jwt_secret_key, algorithms=[cfg.jwt_algorithm])


def _get_fernet(settings: Optional[Settings] = None) -> Fernet:
    cfg = settings or get_settings()
    if cfg.token_encryption_key:
        key_bytes = cfg.token_encryption_key.encode("utf-8")
        return Fernet(key_bytes)
    digest = hashlib.sha256(cfg.jwt_secret_key.encode("utf-8")).digest()
    derived = base64.urlsafe_b64encode(digest)
    return Fernet(derived)


def encrypt_secret_payload(raw_json: str, settings: Optional[Settings] = None) -> str:
    """Encrypt serialized OAuth tokens at rest using Fernet."""
    fernet = _get_fernet(settings)
    return fernet.encrypt(raw_json.encode("utf-8")).decode("utf-8")


def decrypt_secret_payload(encrypted_text: str, settings: Optional[Settings] = None) -> str:
    """Decrypt serialized OAuth tokens; raises ValueError on invalid token."""
    fernet = _get_fernet(settings)
    try:
        return fernet.decrypt(encrypted_text.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Stored credentials could not be decrypted.") from exc
