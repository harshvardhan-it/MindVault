"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed runtime configuration for MindVault backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MindVault"
    environment: str = "development"
    frontend_origin: str = "http://localhost:5173"
    backend_public_url: str = "http://localhost:8000"

    # MongoDB Atlas
    mongodb_uri: str = ""
    mongodb_database: str = "mindvault"
    mongodb_vector_index_name: str = "vector_index"

    # Security & JWT
    jwt_secret_key: str = Field(default="dev-insecure-change-in-production")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440
    token_encryption_key: str = ""

    # NVIDIA NIM API
    nvidia_api_key: str = ""
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_chat_model: str = "nvidia/nemotron-3.5-bolt-e4b"
    nvidia_embedding_model: str = "nvidia/nemotron-3.5-embed-1b"
    nvidia_embedding_dimensions: int = 1024
    nvidia_embedding_version: str = "v1"
    nvidia_request_timeout_seconds: int = 45

    # File storage
    upload_dir: str = "uploads"
    max_upload_size_mb: int = 15

    # OAuth Integrations
    github_client_id: str = ""
    github_client_secret: str = ""
    github_redirect_uri: str = "http://localhost:8000/api/integrations/github/callback"

    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/integrations/google_drive/callback"

    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""
    linkedin_redirect_uri: str = "http://localhost:8000/api/integrations/linkedin/callback"

    @property
    def cors_origins(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.frontend_origin.split(",") if o.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        base = Path(__file__).resolve().parent.parent
        path = (base / self.upload_dir).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def nvidia_configured(self) -> bool:
        return bool(self.nvidia_api_key and self.nvidia_api_key.strip())

    @property
    def mongodb_configured(self) -> bool:
        return bool(self.mongodb_uri and self.mongodb_uri.strip() and "<username>" not in self.mongodb_uri)


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
