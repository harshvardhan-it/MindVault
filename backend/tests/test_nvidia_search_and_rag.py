"""Tests for NVIDIA embedding/chat clients, semantic search, and grounded RAG."""

import math
from typing import Any

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.services.embedding_service import EmbeddingService, NvidiaAPIError, chunk_text
from tests.conftest import register_and_login


def test_chunk_text_respects_token_safety_bounds() -> None:
    long_text = " ".join(f"word{i}" for i in range(900))
    chunks = chunk_text(long_text)
    assert len(chunks) >= 3
    for chunk in chunks:
        assert len(chunk) <= 1500
        assert len(chunk.split(" ")) <= 280


def test_embedding_service_handles_errors_without_leaking_key(monkeypatch: Any) -> None:
    cfg = Settings(nvidia_api_key="nvapi-super-secret-test-key")
    svc = EmbeddingService(settings=cfg)

    def fake_post(self: httpx.Client, url: str, headers: dict, json: dict) -> httpx.Response:
        assert json["input_type"] == "query"
        assert json["truncate"] == "END"
        return httpx.Response(401, json={"detail": "unauthorized"})

    monkeypatch.setattr(httpx.Client, "post", fake_post)
    try:
        svc.generate_embeddings(["hello"], input_type="query")
        assert False, "Expected NvidiaAPIError"
    except NvidiaAPIError as exc:
        assert "nvapi-super-secret-test-key" not in exc.user_message
        assert "authentication failed" in exc.user_message.lower()


def test_embedding_service_truncates_and_renormalizes(monkeypatch: Any) -> None:
    cfg = Settings(nvidia_api_key="nvapi-test-key", nvidia_embedding_dimensions=8)
    svc = EmbeddingService(settings=cfg)

    def fake_post(self: httpx.Client, url: str, headers: dict, json: dict) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [3.0] * 20}]})

    monkeypatch.setattr(httpx.Client, "post", fake_post)
    vector = svc.generate_embeddings(["hello"])[0]

    assert len(vector) == 8
    assert math.isclose(math.sqrt(sum(v * v for v in vector)), 1.0, rel_tol=1e-9)


def test_search_honestly_reports_keyword_fallback_when_atlas_unavailable(client: TestClient) -> None:
    headers = register_and_login(client, "Search User", "search@example.com")
    client.post(
        "/api/knowledge/notes",
        headers=headers,
        json={
            "title": "Transformer Attention",
            "content": "Self-attention computes scaled dot products across query, key, and value vectors.",
            "tags": ["ml", "transformers"],
        },
    )

    resp = client.get("/api/search", headers=headers, params={"q": "scaled dot products"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["search_mode"] == "keyword_fallback"
    assert body["vector_search_available"] is False
    assert body["notice"] is not None
    assert len(body["results"]) == 1
    assert body["results"][0]["title"] == "Transformer Attention"


def test_rag_empty_vault_and_grounded_nvidia_answer(
    client: TestClient,
    test_settings: Settings,
    monkeypatch: Any,
) -> None:
    headers = register_and_login(client, "RAG User", "rag@example.com")

    # Empty vault must respond honestly without calling NVIDIA or fabricating sources
    empty_ask = client.post(
        "/api/assistant/ask",
        headers=headers,
        json={"question": "What did I save about quantum physics?"},
    )
    assert empty_ask.status_code == 200
    assert empty_ask.json()["grounded"] is False
    assert empty_ask.json()["sources"] == []

    # Enable NVIDIA key in test settings and mock NVIDIA HTTP responses
    test_settings.nvidia_api_key = "nvapi-test-key"
    orig_post = httpx.Client.post

    def fake_post(self: httpx.Client, url: Any, **kwargs: Any) -> httpx.Response:
        url_str = str(url)
        if url_str.endswith("/embeddings"):
            inputs = kwargs["json"]["input"]
            return httpx.Response(
                200,
                json={"data": [{"index": i, "embedding": [0.1] * 1024} for i in range(len(inputs))]},
            )
        if url_str.endswith("/chat/completions"):
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "content": "According to your saved notes, MongoDB Atlas Vector Search indexes 1024-dim vectors [Source 1]."
                            }
                        }
                    ]
                },
            )
        return orig_post(self, url, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", fake_post)

    # Create note (now gets real mocked embeddings -> indexed)
    note_resp = client.post(
        "/api/knowledge/notes",
        headers=headers,
        json={
            "title": "Atlas Vector Index",
            "content": "MongoDB Atlas Vector Search indexes 1024-dim vectors using cosine similarity.",
            "tags": ["mongodb", "vector"],
        },
    )
    assert note_resp.status_code == 201
    assert note_resp.json()["processing_status"] == "indexed"

    # Ask grounded question
    ask_resp = client.post(
        "/api/assistant/ask",
        headers=headers,
        json={"question": "How does Atlas Vector Search work in my notes?"},
    )
    assert ask_resp.status_code == 200, ask_resp.text
    data = ask_resp.json()
    assert data["grounded"] is True
    assert len(data["sources"]) == 1
    assert data["sources"][0]["title"] == "Atlas Vector Index"
    assert "[Source 1]" in data["answer"]

    # Conversation persisted and listed
    conv_list = client.get("/api/assistant/conversations", headers=headers)
    assert conv_list.status_code == 200
    assert len(conv_list.json()) == 2  # empty-vault conversation + grounded conversation
