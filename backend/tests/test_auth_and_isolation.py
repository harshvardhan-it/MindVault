"""Tests for authentication, JWT validation, and cross-user isolation."""

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database_connected"] is True


def test_register_login_and_me(client: TestClient) -> None:
    reg = client.post(
        "/api/auth/register",
        json={"name": "Ada Lovelace", "email": "ada@example.com", "password": "Password123!"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert reg.json()["user"]["email"] == "ada@example.com"

    # Duplicate email fails with 409
    dup = client.post(
        "/api/auth/register",
        json={"name": "Ada Two", "email": "ADA@example.com", "password": "Password123!"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "ada@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Correct login succeeds
    good_login = client.post(
        "/api/auth/login",
        json={"email": "ada@example.com", "password": "Password123!"},
    )
    assert good_login.status_code == 200

    # Protected /me works with token and rejects missing/tampered token
    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["name"] == "Ada Lovelace"

    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401


def test_user_data_isolation(client: TestClient) -> None:
    headers_a = register_and_login(client, "User A", "a@example.com")
    headers_b = register_and_login(client, "User B", "b@example.com")

    created = client.post(
        "/api/knowledge/notes",
        headers=headers_a,
        json={"title": "User A Secret Note", "content": "Private architecture notes.", "tags": ["Secret"]},
    )
    assert created.status_code == 201
    item_id = created.json()["id"]

    # User B sees 0 items
    list_b = client.get("/api/knowledge", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    # User B cannot read, edit, reindex, or delete User A's note
    assert client.get(f"/api/knowledge/{item_id}", headers=headers_b).status_code == 404
    assert (
        client.put(
            f"/api/knowledge/{item_id}",
            headers=headers_b,
            json={"title": "Hijacked"},
        ).status_code
        == 404
    )
    assert client.post(f"/api/knowledge/{item_id}/reindex", headers=headers_b).status_code == 404
    assert client.delete(f"/api/knowledge/{item_id}", headers=headers_b).status_code == 404

    # User A can still read it
    assert client.get(f"/api/knowledge/{item_id}", headers=headers_a).status_code == 200
