"""Pytest configuration and isolated test database fixtures."""

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Ensure deterministic mock mode and isolated SQLite test DB before importing app
os.environ["DATABASE_URL"] = "sqlite:///./test_aisoft.db"
os.environ["LLM_MODE"] = "mock"
os.environ["SANDBOX_MODE"] = "mock"
os.environ["GITHUB_MODE"] = "mock"
os.environ["WORKFLOW_DISPATCH_MODE"] = "inline"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-at-least-32-chars-long"

from app.database import get_db
from app.main import app
from app.models import Base
from app.api.routes import execution as execution_routes
from app.api.routes import workflows as workflow_routes


TEST_ENGINE = create_engine(
    "sqlite:///./test_aisoft.db",
    connect_args={"check_same_thread": False},
    future=True,
)
TestSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=TEST_ENGINE,
    expire_on_commit=False,
    class_=Session,
)


@pytest.fixture(autouse=True)
def clean_db() -> Generator[None, None, None]:
    Base.metadata.drop_all(bind=TEST_ENGINE)
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield


@pytest.fixture
def client(monkeypatch) -> Generator[TestClient, None, None]:
    def _override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(workflow_routes, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(execution_routes, "SessionLocal", TestSessionLocal)
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register_and_login(client: TestClient, email: str, org_name: str) -> tuple[dict[str, str], dict]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": "StrongPassword123!",
            "organization_name": org_name,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]
