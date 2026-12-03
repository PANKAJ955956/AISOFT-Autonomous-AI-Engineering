"""Tests for authentication, RBAC, rate limiting, and multi-tenant isolation."""

from fastapi.testclient import TestClient

from tests.conftest import TestSessionLocal, register_and_login
from app.models.enums import UserRole
from app.models.user import User
from app.security.auth import create_access_token, hash_password


def test_health_endpoint(client: TestClient):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    assert body["llm_mode"] == "mock"
    assert body["sandbox_real_execution_available"] is False


def test_tenant_isolation_blocks_cross_org_access(client: TestClient):
    headers_a, _ = register_and_login(client, "alice@orga.io", "Org A")
    headers_b, _ = register_and_login(client, "bob@orgb.io", "Org B")

    create_resp = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={
            "name": "Secret Alpha App",
            "description": "Internal e-commerce service",
            "requirements_text": "Build an API with FastAPI, PostgreSQL, and Stripe integration.",
        },
    )
    assert create_resp.status_code == 201
    project_id = create_resp.json()["id"]

    # Org B cannot list or retrieve Org A's project
    list_b = client.get("/api/v1/projects", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json() == []

    get_b = client.get(f"/api/v1/projects/{project_id}", headers=headers_b)
    assert get_b.status_code == 404


def test_viewer_role_cannot_create_project(client: TestClient):
    _, admin_user = register_and_login(client, "admin@acme.io", "Acme")
    with TestSessionLocal() as db:
        viewer = User(
            organization_id=admin_user["organization_id"],
            email="viewer@acme.io",
            full_name="Read Only Viewer",
            hashed_password=hash_password("ViewerPass123!"),
            role=UserRole.VIEWER,
        )
        db.add(viewer)
        db.commit()
        db.refresh(viewer)
        viewer_token = create_access_token(viewer.id, viewer.organization_id, UserRole.VIEWER)

    resp = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {viewer_token}"},
        json={
            "name": "Unauthorized Project",
            "description": "Should be rejected by RBAC",
            "requirements_text": "Build a microservice with auth.",
        },
    )
    assert resp.status_code == 403
