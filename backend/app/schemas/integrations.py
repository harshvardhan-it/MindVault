"""External OAuth integration schemas."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel

ProviderName = Literal["github", "google_drive", "linkedin"]
ConnectionStatus = Literal[
    "not_connected",
    "connected",
    "expired",
    "error",
    "configuration_required",
]


class IntegrationStatusResponse(BaseModel):
    provider: ProviderName
    display_name: str
    description: str
    configured: bool
    connection_status: ConnectionStatus
    account_label: Optional[str] = None
    last_sync_at: Optional[datetime] = None
    last_error: Optional[str] = None
    missing_env_vars: List[str] = []
    capabilities: List[str] = []
    limitations: Optional[str] = None


class IntegrationConnectResponse(BaseModel):
    provider: ProviderName
    authorization_url: str


class IntegrationSyncResponse(BaseModel):
    provider: ProviderName
    imported_count: int
    updated_count: int
    skipped_count: int
    message: str
