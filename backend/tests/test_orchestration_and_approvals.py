"""Tests for LangGraph orchestration, persistence, HITL pause/resume, and self-repair."""

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def test_full_e2e_workflow_with_clarification_and_publish_approval(client: TestClient):
    headers, _ = register_and_login(client, "lead@ecommerce.dev", "ShopCorp")

    # Short requirement triggers clarification_gate first!
    proj_resp = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": "ShopFlow E-Commerce",
            "description": "Full-stack store",
            "requirements_text": "Build an e-commerce store with Stripe.",
            "target_repo": "shopcorp/shopflow",
        },
    )
    assert proj_resp.status_code == 201
    project_id = proj_resp.json()["id"]

    wf_resp = client.post(
        "/api/v1/workflows",
        headers=headers,
        json={"project_id": project_id, "max_retries": 3},
    )
    assert wf_resp.status_code == 201
    wf = wf_resp.json()
    assert wf["status"] == "waiting_approval"
    assert wf["current_stage"] == "clarification_gate"

    # Decide clarification approval -> resumes graph until human_approval (GitHub publish gate)
    approvals_1 = client.get(f"/api/v1/approvals?workflow_id={wf['id']}", headers=headers).json()
    assert len(approvals_1) == 1
    assert approvals_1[0]["approval_type"] == "requirement_clarification"

    dec_1 = client.post(
        f"/api/v1/approvals/{approvals_1[0]['id']}/decide",
        headers=headers,
        json={
            "decision": "approved",
            "comment": "Use USD and US sales tax.",
            "clarification_answers": {"currency": "USD"},
        },
    )
    assert dec_1.status_code == 200

    wf_mid = client.get(f"/api/v1/workflows/{wf['id']}", headers=headers).json()
    assert wf_mid["status"] == "waiting_approval"
    assert wf_mid["current_stage"] == "human_approval"

    # Verify checkpoints, tasks, artifacts, agent executions, and test results persisted
    checkpoints = client.get(f"/api/v1/workflows/{wf['id']}/checkpoints", headers=headers).json()
    assert len(checkpoints) >= 4

    tasks = client.get(f"/api/v1/tasks?workflow_id={wf['id']}", headers=headers).json()
    assert len(tasks) == 4
    assert all(t["status"] == "completed" for t in tasks)

    artifacts = client.get(f"/api/v1/artifacts?workflow_id={wf['id']}", headers=headers).json()
    file_paths = {a["file_path"] for a in artifacts}
    assert "docs/PRD.md" in file_paths
    assert "docs/ARCHITECTURE.md" in file_paths
    assert "docs/SECURITY_REPORT.md" in file_paths
    assert "docs/CODE_REVIEW.md" in file_paths

    quality = client.get(f"/api/v1/artifacts/quality?workflow_id={wf['id']}", headers=headers).json()
    assert len(quality["test_results"]) == 1
    assert quality["test_results"][0]["passed"] is True
    assert quality["test_results"][0]["is_simulated"] is True

    # Approve GitHub publishing -> creates simulated PR and marks workflow completed
    approvals_2 = client.get(f"/api/v1/approvals?workflow_id={wf['id']}", headers=headers).json()
    pending_pub = [a for a in approvals_2 if a["status"] == "pending"][0]
    assert pending_pub["approval_type"] == "github_publish"

    dec_2 = client.post(
        f"/api/v1/approvals/{pending_pub['id']}/decide",
        headers=headers,
        json={"decision": "approved", "comment": "Ship PR for team review."},
    )
    assert dec_2.status_code == 200

    wf_done = client.get(f"/api/v1/workflows/{wf['id']}", headers=headers).json()
    assert wf_done["status"] == "completed"
    assert wf_done["current_stage"] == "completed"

    prs = client.get(f"/api/v1/github/pull-requests?project_id={project_id}", headers=headers).json()
    assert len(prs) == 1
    assert prs[0]["review_status"] == "awaiting_human_merge"
    assert prs[0]["is_simulated"] is True


def test_self_repair_loop_recovers_from_test_failure(client: TestClient):
    headers, _ = register_and_login(client, "qa@repair.dev", "RepairLab")
    proj_resp = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": "SelfRepair Commerce",
            "description": "Tests automated debugging and retry loop",
            "requirements_text": (
                "Build a complete e-commerce platform with authentication, catalog, "
                "shopping cart, Stripe payments, PostgreSQL database, and responsive UI."
            ),
            "config_json": {"simulate_bug_once": True},
        },
    )
    project_id = proj_resp.json()["id"]

    wf_resp = client.post(
        "/api/v1/workflows",
        headers=headers,
        json={"project_id": project_id, "max_retries": 3, "auto_approve_clarifications": True},
    )
    assert wf_resp.status_code == 201
    wf = wf_resp.json()
    # Should fail test once, self-repair, re-test and pass, then pause at human_approval
    assert wf["retry_count"] == 1
    assert wf["current_stage"] == "human_approval"

    quality = client.get(f"/api/v1/artifacts/quality?workflow_id={wf['id']}", headers=headers).json()
    assert len(quality["test_results"]) == 2
    passed_flags = [r["passed"] for r in quality["test_results"]]
    assert False in passed_flags and True in passed_flags
