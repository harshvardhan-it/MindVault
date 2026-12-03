"""External OAuth 2.0 integration routes."""

from typing import Any, Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query
from fastapi.responses import RedirectResponse
from pymongo.database import Database

from app.config import Settings, get_settings
from app.database import get_database
from app.schemas.auth import MessageAck
from app.schemas.integrations import (
    IntegrationConnectResponse,
    IntegrationStatusResponse,
    IntegrationSyncResponse,
    ProviderName,
)
from app.services.auth_service import get_current_user
from app.services.integration_service import (
    create_oauth_authorization_url,
    disconnect_integration,
    handle_oauth_callback,
    list_integration_statuses,
    sync_integration,
)

router = APIRouter(prefix="/api/integrations", tags=["Integrations"])


@router.get("", response_model=list[IntegrationStatusResponse])
def get_integrations(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> list[IntegrationStatusResponse]:
    return list_integration_statuses(db, current_user["_id"], settings)


@router.post("/{provider}/connect", response_model=IntegrationConnectResponse)
def connect_provider(
    provider: ProviderName,
    current_user: dict[str, Any] = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> IntegrationConnectResponse:
    return create_oauth_authorization_url(
        provider=provider,
        user_id=current_user["_id"],
        user_email=current_user["email"],
        settings=settings,
    )


@router.get("/{provider}/callback")
def oauth_callback(
    provider: ProviderName,
    code: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    error: Optional[str] = Query(default=None),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    frontend_base = settings.cors_origins[0].rstrip("/")
    if error or not code or not state:
        params = urlencode({"provider": provider, "status": "error", "detail": error or "Authorization cancelled."})
        return RedirectResponse(url=f"{frontend_base}/integrations?{params}")

    try:
        handle_oauth_callback(db, provider, code, state, settings)
        params = urlencode({"provider": provider, "status": "connected"})
        return RedirectResponse(url=f"{frontend_base}/integrations?{params}")
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("OAuth callback error for %s: %s", provider, exc)
        detail = getattr(exc, "detail", "OAuth authorization failed.")
        params = urlencode({"provider": provider, "status": "error", "detail": str(detail)})
        return RedirectResponse(url=f"{frontend_base}/integrations?{params}")


@router.post("/{provider}/sync", response_model=IntegrationSyncResponse)
def sync_provider(
    provider: ProviderName,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
    settings: Settings = Depends(get_settings),
) -> IntegrationSyncResponse:
    return sync_integration(db, current_user["_id"], provider, settings)


@router.delete("/{provider}", response_model=MessageAck)
def disconnect_provider(
    provider: ProviderName,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> MessageAck:
    disconnect_integration(db, current_user["_id"], provider)
    return MessageAck(message=f"{provider} disconnected.")
