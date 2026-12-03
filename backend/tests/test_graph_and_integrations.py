"""Tests for deterministic Knowledge Graph and OAuth 2.0 integrations."""

import json
from typing import Any

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.database import INTEGRATIONS_COL
from app.utils.security import decrypt_secret_payload
from tests.conftest import register_and_login


def test_knowledge_graph_real_relationships_and_empty_state(client: TestClient) -> None:
    headers = register_and_login(client, "Graph User", "graph@example.com")

    # Empty vault -> empty graph
    empty_graph = client.get("/api/graph", headers=headers)
    assert empty_graph.status_code == 200
    assert empty_graph.json()["nodes"] == []
    assert empty_graph.json()["edges"] == []

    # Create three notes: two share tags, one explicitly references another, third is isolated
    client.post(
        "/api/knowledge/notes",
        headers=headers,
        json={"title": "RAG Pipeline", "content": "See [[Vector Embeddings]] for indexing.", "tags": ["ai"]},
    )
    client.post(
        "/api/knowledge/notes",
        headers=headers,
        json={"title": "Vector Embeddings", "content": "Dense vectors in 1024 dimensions.", "tags": ["ai", "search"]},
    )
    client.post(
        "/api/knowledge/notes",
        headers=headers,
        json={"title": "Cooking Recipes", "content": "Pasta with basil.", "tags": ["food"]},
    )

    graph = client.post("/api/graph/rebuild", headers=headers).json()
    assert len(graph["nodes"]) == 3
    rel_types = {e["relationship_type"] for e in graph["edges"]}
    assert "shared_tag" in rel_types
    assert "explicit_reference" in rel_types
    # Cooking Recipes must not have spurious edges
    cooking_node_id = next(n["id"] for n in graph["nodes"] if n["label"] == "Cooking Recipes")
    assert all(e["source"] != cooking_node_id and e["target"] != cooking_node_id for e in graph["edges"])


def test_integrations_honest_config_and_encrypted_oauth_flow(
    client: TestClient,
    test_settings: Settings,
    mock_db: Any,
    monkeypatch: Any,
) -> None:
    headers = register_and_login(client, "Int User", "int@example.com")

    # Unconfigured OAuth -> configuration_required
    status_resp = client.get("/api/integrations", headers=headers)
    assert status_resp.status_code == 200
    providers = {p["provider"]: p for p in status_resp.json()}
    assert providers["github"]["connection_status"] == "configuration_required"
    assert "GITHUB_CLIENT_ID" in providers["github"]["missing_env_vars"]

    # Attempting connect when unconfigured returns 503
    assert client.post("/api/integrations/github/connect", headers=headers).status_code == 503

    # Configure GitHub OAuth in test settings
    test_settings.github_client_id = "gh-client-123"
    test_settings.github_client_secret = "gh-secret-456"

    connect_resp = client.post("/api/integrations/github/connect", headers=headers)
    assert connect_resp.status_code == 200
    auth_url = connect_resp.json()["authorization_url"]
    assert "https://github.com/login/oauth/authorize" in auth_url
    state_param = auth_url.split("state=")[1].split("&")[0]

    # Mock GitHub OAuth exchange + userinfo + repo sync
    orig_post = httpx.Client.post
    orig_get = httpx.Client.get

    def fake_post(self: httpx.Client, url: Any, **kwargs: Any) -> httpx.Response:
        url_str = str(url)
        if "github.com/login/oauth/access_token" in url_str:
            return httpx.Response(200, json={"access_token": "gho_real_secret_token", "token_type": "bearer"})
        return orig_post(self, url, **kwargs)

    def fake_get(self: httpx.Client, url: Any, **kwargs: Any) -> httpx.Response:
        url_str = str(url)
        if url_str == "https://api.github.com/user":
            return httpx.Response(200, json={"id": 42, "login": "octocat"})
        if "api.github.com/user/repos" in url_str:
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 999,
                        "full_name": "octocat/mindvault-demo",
                        "description": "Knowledge demo repo",
                        "language": "Python",
                        "html_url": "https://github.com/octocat/mindvault-demo",
                        "owner": {"login": "octocat"},
                    }
                ],
            )
        if "/readme" in url_str:
            return httpx.Response(200, json={"content": "SGVsbG8gZnJvbSBHaXRIdWIgUkVBRE1F"})
        return orig_get(self, url, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", fake_post)
    monkeypatch.setattr(httpx.Client, "get", fake_get)

    cb = client.get(
        "/api/integrations/github/callback",
        params={"code": "oauth-code-1", "state": state_param},
        follow_redirects=False,
    )
    assert cb.status_code in (302, 307)
    assert "status=connected" in cb.headers["location"]

    # Verify token is encrypted at rest in MongoDB
    stored = mock_db[INTEGRATIONS_COL].find_one({"provider": "github"})
    assert stored is not None
    assert "gho_real_secret_token" not in stored["encrypted_tokens"]
    decrypted = json.loads(decrypt_secret_payload(stored["encrypted_tokens"], settings=test_settings))
    assert decrypted["access_token"] == "gho_real_secret_token"

    # Sync imports the repo into knowledge_items
    sync_resp = client.post("/api/integrations/github/sync", headers=headers)
    assert sync_resp.status_code == 200
    assert sync_resp.json()["imported_count"] == 1

    # Disconnect removes integration record
    del_resp = client.delete("/api/integrations/github", headers=headers)
    assert del_resp.status_code == 200
    assert mock_db[INTEGRATIONS_COL].count_documents({"provider": "github"}) == 0
