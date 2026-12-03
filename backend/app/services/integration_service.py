"""Official OAuth 2.0 external integrations (GitHub, Google Drive, LinkedIn)."""

import base64
import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlencode

import httpx
import jwt
from bson import ObjectId
from fastapi import HTTPException, status
from pymongo.database import Database

from app.config import Settings
from app.database import INTEGRATIONS_COL, KNOWLEDGE_ITEMS_COL
from app.schemas.integrations import (
    IntegrationConnectResponse,
    IntegrationStatusResponse,
    IntegrationSyncResponse,
    ProviderName,
)
from app.services.embedding_service import EmbeddingService, compute_content_hash
from app.services.knowledge_service import _build_summary, index_knowledge_item
from app.utils.security import create_access_token, decrypt_secret_payload, decode_access_token, encrypt_secret_payload

logger = logging.getLogger(__name__)

PROVIDER_METADATA: dict[ProviderName, dict[str, Any]] = {
    "github": {
        "display_name": "GitHub",
        "description": "Import your accessible repositories and README documentation via official GitHub OAuth.",
        "capabilities": [
            "Read-only access to authorized repositories",
            "Import repository descriptions and README content",
        ],
        "limitations": None,
    },
    "google_drive": {
        "display_name": "Google Drive",
        "description": "Import Google Docs and plain-text/Markdown files using read-only Google Drive API scopes.",
        "capabilities": [
            "Minimal read-only drive.readonly scope",
            "Export Google Docs as clean text into your vault",
        ],
        "limitations": "Large binary PDFs in Google Drive are listed with links; Google Docs and text files are extracted directly.",
    },
    "linkedin": {
        "display_name": "LinkedIn",
        "description": "Connect via official LinkedIn OpenID Connect to record your verified LinkedIn identity in MindVault.",
        "capabilities": [
            "Official OpenID Connect (openid, profile, email) authorization",
        ],
        "limitations": (
            "LinkedIn restricts general user posts, saved items, and feed APIs to approved enterprise Marketing/Partner products. "
            "Standard OAuth apps can only import your basic profile identity."
        ),
    },
}


def _provider_credentials(provider: ProviderName, settings: Settings) -> tuple[str, str, str, list[str]]:
    if provider == "github":
        missing = [k for k, v in [("GITHUB_CLIENT_ID", settings.github_client_id), ("GITHUB_CLIENT_SECRET", settings.github_client_secret)] if not v]
        return settings.github_client_id, settings.github_client_secret, settings.github_redirect_uri, missing
    if provider == "google_drive":
        missing = [k for k, v in [("GOOGLE_CLIENT_ID", settings.google_client_id), ("GOOGLE_CLIENT_SECRET", settings.google_client_secret)] if not v]
        return settings.google_client_id, settings.google_client_secret, settings.google_redirect_uri, missing
    missing = [k for k, v in [("LINKEDIN_CLIENT_ID", settings.linkedin_client_id), ("LINKEDIN_CLIENT_SECRET", settings.linkedin_client_secret)] if not v]
    return settings.linkedin_client_id, settings.linkedin_client_secret, settings.linkedin_redirect_uri, missing


def list_integration_statuses(db: Database, user_id: ObjectId, settings: Settings) -> list[IntegrationStatusResponse]:
    stored_by_provider = {
        doc["provider"]: doc
        for doc in db[INTEGRATIONS_COL].find({"user_id": user_id})
    }

    statuses: list[IntegrationStatusResponse] = []
    for provider in ("github", "google_drive", "linkedin"):
        meta = PROVIDER_METADATA[provider]
        _, _, _, missing = _provider_credentials(provider, settings)
        configured = len(missing) == 0
        stored = stored_by_provider.get(provider)

        if not configured:
            conn_status = "configuration_required"
        elif stored:
            conn_status = stored.get("connection_status", "not_connected")
        else:
            conn_status = "not_connected"

        statuses.append(
            IntegrationStatusResponse(
                provider=provider,
                display_name=meta["display_name"],
                description=meta["description"],
                configured=configured,
                connection_status=conn_status,
                account_label=stored.get("account_label") if stored else None,
                last_sync_at=stored.get("last_sync_at") if stored else None,
                last_error=stored.get("last_error") if stored else None,
                missing_env_vars=missing,
                capabilities=meta["capabilities"],
                limitations=meta["limitations"],
            )
        )
    return statuses


def create_oauth_authorization_url(
    provider: ProviderName,
    user_id: ObjectId,
    user_email: str,
    settings: Settings,
) -> IntegrationConnectResponse:
    client_id, _, redirect_uri, missing = _provider_credentials(provider, settings)
    if missing:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{PROVIDER_METADATA[provider]['display_name']} OAuth is not configured on this server. Missing: {', '.join(missing)}.",
        )

    state_token = create_access_token(
        subject=f"oauth:{provider}:{user_id}",
        email=user_email,
        settings=settings,
        expires_minutes=15,
    )

    if provider == "github":
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": "read:user repo",
            "state": state_token,
        }
        url = f"https://github.com/login/oauth/authorize?{urlencode(params)}"
    elif provider == "google_drive":
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "https://www.googleapis.com/auth/drive.readonly https://www.googleapis.com/auth/userinfo.email",
            "access_type": "offline",
            "prompt": "consent",
            "state": state_token,
        }
        url = f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"
    else:
        params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": "openid profile email",
            "state": state_token,
        }
        url = f"https://www.linkedin.com/oauth/v2/authorization?{urlencode(params)}"

    return IntegrationConnectResponse(provider=provider, authorization_url=url)


def handle_oauth_callback(
    db: Database,
    provider: ProviderName,
    code: str,
    state: str,
    settings: Settings,
) -> dict[str, Any]:
    client_id, client_secret, redirect_uri, missing = _provider_credentials(provider, settings)
    if missing:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{provider} OAuth credentials are not configured.",
        )

    try:
        decoded = decode_access_token(state, settings=settings)
        sub = decoded.get("sub", "")
        prefix = f"oauth:{provider}:"
        if not sub.startswith(prefix):
            raise ValueError("State mismatch")
        user_id = ObjectId(sub[len(prefix) :])
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OAuth state parameter.",
        ) from exc

    token_data, account_id, account_label = _exchange_code_for_tokens(
        provider, code, client_id, client_secret, redirect_uri
    )
    encrypted = encrypt_secret_payload(json.dumps(token_data), settings=settings)
    now = datetime.now(timezone.utc)

    db[INTEGRATIONS_COL].update_one(
        {"user_id": user_id, "provider": provider},
        {
            "$set": {
                "provider_account_id": account_id,
                "account_label": account_label,
                "encrypted_tokens": encrypted,
                "connection_status": "connected",
                "last_error": None,
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now, "last_sync_at": None},
        },
        upsert=True,
    )
    return {"provider": provider, "account_label": account_label, "status": "connected"}


def _ensure_ok(resp: httpx.Response, provider: ProviderName) -> None:
    if resp.status_code == 401:
        raise HTTPException(
            status_code=401,
            detail=f"{PROVIDER_METADATA[provider]['display_name']} token expired or revoked.",
        )
    if resp.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"{PROVIDER_METADATA[provider]['display_name']} returned HTTP {resp.status_code}.",
        )


def _exchange_code_for_tokens(
    provider: ProviderName,
    code: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
) -> tuple[dict[str, Any], str, str]:
    try:
        with httpx.Client(timeout=15.0) as client:
            if provider == "github":
                resp = client.post(
                    "https://github.com/login/oauth/access_token",
                    headers={"Accept": "application/json"},
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "code": code,
                        "redirect_uri": redirect_uri,
                    },
                )
                _ensure_ok(resp, provider)
                token_json = resp.json()
                access_token = token_json.get("access_token")
                if not access_token:
                    raise HTTPException(status_code=400, detail="GitHub did not issue an access token.")
                user_resp = client.get(
                    "https://api.github.com/user",
                    headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"},
                )
                _ensure_ok(user_resp, provider)
                u = user_resp.json()
                return token_json, str(u.get("id", "")), f"@{u.get('login', 'github-user')}"

            if provider == "google_drive":
                resp = client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "code": code,
                        "grant_type": "authorization_code",
                        "redirect_uri": redirect_uri,
                    },
                )
                _ensure_ok(resp, provider)
                token_json = resp.json()
                access_token = token_json.get("access_token")
                if not access_token:
                    raise HTTPException(status_code=400, detail="Google did not issue an access token.")
                info_resp = client.get(
                    "https://www.googleapis.com/oauth2/v2/userinfo",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                _ensure_ok(info_resp, provider)
                u = info_resp.json()
                return token_json, str(u.get("id", "")), u.get("email") or "Google Drive Account"

            # LinkedIn OpenID Connect
            resp = client.post(
                "https://www.linkedin.com/oauth/v2/accessToken",
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": redirect_uri,
                    "client_id": client_id,
                    "client_secret": client_secret,
                },
            )
            _ensure_ok(resp, provider)
            token_json = resp.json()
            access_token = token_json.get("access_token")
            if not access_token:
                raise HTTPException(status_code=400, detail="LinkedIn did not issue an access token.")
            info_resp = client.get(
                "https://api.linkedin.com/v2/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            _ensure_ok(info_resp, provider)
            u = info_resp.json()
            label = u.get("name") or u.get("email") or "LinkedIn Member"
            return token_json, str(u.get("sub", "")), label
    except httpx.HTTPError as exc:
        logger.error("OAuth token exchange failed for %s: %s", provider, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not complete OAuth authorization with {PROVIDER_METADATA[provider]['display_name']}.",
        ) from exc


def disconnect_integration(db: Database, user_id: ObjectId, provider: ProviderName) -> None:
    db[INTEGRATIONS_COL].delete_one({"user_id": user_id, "provider": provider})


def sync_integration(
    db: Database,
    user_id: ObjectId,
    provider: ProviderName,
    settings: Settings,
    embedding_service: Optional[EmbeddingService] = None,
) -> IntegrationSyncResponse:
    record = db[INTEGRATIONS_COL].find_one({"user_id": user_id, "provider": provider})
    if not record or record.get("connection_status") != "connected" or not record.get("encrypted_tokens"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{PROVIDER_METADATA[provider]['display_name']} is not connected.",
        )

    try:
        tokens = json.loads(decrypt_secret_payload(record["encrypted_tokens"], settings=settings))
    except ValueError as exc:
        db[INTEGRATIONS_COL].update_one(
            {"_id": record["_id"]},
            {"$set": {"connection_status": "error", "last_error": str(exc)}},
        )
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    access_token = tokens.get("access_token")
    if not access_token:
        raise HTTPException(status_code=400, detail="Stored OAuth access token is missing.")

    try:
        imported_items = _fetch_provider_items(provider, access_token)
    except HTTPException as exc:
        if exc.status_code == 401:
            db[INTEGRATIONS_COL].update_one(
                {"_id": record["_id"]},
                {"$set": {"connection_status": "expired", "last_error": "OAuth token expired. Please reconnect."}},
            )
        else:
            db[INTEGRATIONS_COL].update_one(
                {"_id": record["_id"]},
                {"$set": {"last_error": exc.detail}},
            )
        raise

    imported_count = 0
    updated_count = 0
    skipped_count = 0
    now = datetime.now(timezone.utc)

    for entry in imported_items:
        external_id = entry["external_id"]
        title = entry["title"][:200]
        content = entry["content"][:150000]
        new_hash = compute_content_hash(title, content)
        existing = db[KNOWLEDGE_ITEMS_COL].find_one(
            {
                "user_id": user_id,
                "source.provider": provider,
                "source.external_id": external_id,
            }
        )
        if existing:
            if existing.get("content_hash") == new_hash:
                skipped_count += 1
                continue
            db[KNOWLEDGE_ITEMS_COL].update_one(
                {"_id": existing["_id"]},
                {
                    "$set": {
                        "title": title,
                        "content": content,
                        "summary": _build_summary(content),
                        "tags": entry["tags"],
                        "updated_at": now,
                    }
                },
            )
            refreshed = db[KNOWLEDGE_ITEMS_COL].find_one({"_id": existing["_id"]})
            assert refreshed is not None
            index_knowledge_item(db, refreshed, settings, embedding_service=embedding_service, force_reindex=True)
            updated_count += 1
        else:
            new_doc: dict[str, Any] = {
                "user_id": user_id,
                "title": title,
                "content": content,
                "summary": _build_summary(content),
                "type": provider,
                "tags": entry["tags"],
                "source": {
                    "url": entry.get("url"),
                    "provider": provider,
                    "external_id": external_id,
                    "collection_key": entry.get("collection_key"),
                },
                "content_hash": new_hash,
                "processing_status": "processing",
                "processing_error": None,
                "chunk_count": 0,
                "created_at": now,
                "updated_at": now,
            }
            res = db[KNOWLEDGE_ITEMS_COL].insert_one(new_doc)
            new_doc["_id"] = res.inserted_id
            index_knowledge_item(db, new_doc, settings, embedding_service=embedding_service, force_reindex=True)
            imported_count += 1

    db[INTEGRATIONS_COL].update_one(
        {"_id": record["_id"]},
        {"$set": {"last_sync_at": now, "last_error": None, "updated_at": now}},
    )

    return IntegrationSyncResponse(
        provider=provider,
        imported_count=imported_count,
        updated_count=updated_count,
        skipped_count=skipped_count,
        message=f"Synced {imported_count} new, {updated_count} updated, {skipped_count} unchanged items.",
    )


def _fetch_provider_items(provider: ProviderName, access_token: str) -> list[dict[str, Any]]:
    try:
        with httpx.Client(timeout=20.0) as client:
            if provider == "github":
                repos_resp = client.get(
                    "https://api.github.com/user/repos?sort=updated&per_page=15",
                    headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"},
                )
                _ensure_ok(repos_resp, provider)
                items: list[dict[str, Any]] = []
                for repo in repos_resp.json():
                    full_name = repo["full_name"]
                    readme_text = ""
                    readme_resp = client.get(
                        f"https://api.github.com/repos/{full_name}/readme",
                        headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"},
                    )
                    if readme_resp.status_code == 200:
                        encoded = readme_resp.json().get("content", "")
                        if encoded:
                            readme_text = base64.b64decode(encoded).decode("utf-8", errors="ignore")
                    desc = repo.get("description") or "No repository description."
                    lang = repo.get("language") or "general"
                    body = f"Repository: {full_name}\nLanguage: {lang}\nDescription: {desc}\n\n{readme_text}".strip()
                    items.append(
                        {
                            "external_id": str(repo["id"]),
                            "title": f"GitHub: {full_name}",
                            "content": body,
                            "url": repo.get("html_url"),
                            "collection_key": f"github:{repo.get('owner', {}).get('login', 'user')}",
                            "tags": [t for t in ["github", lang.lower()] if t],
                        }
                    )
                return items

            if provider == "google_drive":
                files_resp = client.get(
                    "https://www.googleapis.com/drive/v3/files",
                    params={
                        "pageSize": 15,
                        "fields": "files(id,name,mimeType,webViewLink,modifiedTime)",
                        "q": "trashed = false",
                    },
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                _ensure_ok(files_resp, provider)
                items = []
                for f in files_resp.json().get("files", []):
                    mime = f.get("mimeType", "")
                    text_body = f"Google Drive file: {f['name']} ({mime})"
                    if mime == "application/vnd.google-apps.document":
                        exp = client.get(
                            f"https://www.googleapis.com/drive/v3/files/{f['id']}/export",
                            params={"mimeType": "text/plain"},
                            headers={"Authorization": f"Bearer {access_token}"},
                        )
                        if exp.status_code == 200 and exp.text.strip():
                            text_body = exp.text.strip()
                    elif mime.startswith("text/"):
                        dl = client.get(
                            f"https://www.googleapis.com/drive/v3/files/{f['id']}",
                            params={"alt": "media"},
                            headers={"Authorization": f"Bearer {access_token}"},
                        )
                        if dl.status_code == 200 and dl.text.strip():
                            text_body = dl.text.strip()
                    items.append(
                        {
                            "external_id": f["id"],
                            "title": f["name"],
                            "content": text_body,
                            "url": f.get("webViewLink"),
                            "collection_key": "google_drive",
                            "tags": ["google-drive"],
                        }
                    )
                return items

            # LinkedIn OpenID userinfo
            info_resp = client.get(
                "https://api.linkedin.com/v2/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            _ensure_ok(info_resp, provider)
            u = info_resp.json()
            summary = (
                f"LinkedIn Verified Profile\n"
                f"Name: {u.get('name', 'Unknown')}\n"
                f"Email: {u.get('email', 'Not provided')}\n"
                f"Note: LinkedIn OpenID Connect provides verified identity metadata only."
            )
            return [
                {
                    "external_id": str(u.get("sub", "profile")),
                    "title": f"LinkedIn Profile: {u.get('name', 'Member')}",
                    "content": summary,
                    "url": "https://www.linkedin.com",
                    "collection_key": "linkedin",
                    "tags": ["linkedin", "profile"],
                }
            ]
    except httpx.HTTPError as exc:
        logger.error("Integration sync failed for %s: %s", provider, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch data from {PROVIDER_METADATA[provider]['display_name']}.",
        ) from exc
