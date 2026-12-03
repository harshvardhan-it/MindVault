"""Shared pytest fixtures using mongomock and isolated temporary upload storage."""

from pathlib import Path
from typing import Generator

import mongomock
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.database import db_manager, get_database
from app.main import create_app
from app.utils.rate_limit import ai_rate_limiter, auth_rate_limiter


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        app_name="MindVault-Test",
        environment="test",
        frontend_origin="http://localhost:5173",
        mongodb_uri="mongodb://localhost:27017",
        mongodb_database="mindvault_test",
        jwt_secret_key="test-jwt-secret-key-for-mindvault-suite",
        nvidia_api_key="",
        github_client_id="",
        github_client_secret="",
        google_client_id="",
        google_client_secret="",
        linkedin_client_id="",
        linkedin_client_secret="",
        upload_dir=str(tmp_path / "uploads"),
        max_upload_size_mb=5,
    )


@pytest.fixture()
def mock_db() -> Generator[mongomock.Database, None, None]:
    client = mongomock.MongoClient()
    db = client["mindvault_test"]
    db_manager.set_database_for_testing(db)
    yield db
    db_manager.disconnect()


@pytest.fixture()
def client(mock_db: mongomock.Database, test_settings: Settings) -> Generator[TestClient, None, None]:
    auth_rate_limiter.reset()
    ai_rate_limiter.reset()

    app = create_app(test_settings)
    app.dependency_overrides[get_database] = lambda: mock_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    # Bypass real network DB connect in lifespan during tests
    with TestClient(app) as tc:
        db_manager.set_database_for_testing(mock_db)
        yield tc

    app.dependency_overrides.clear()


def register_and_login(client: TestClient, name: str, email: str, password: str = "StrongPass123!") -> dict[str, str]:
    resp = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
