"""Working CLI demo script running an end-to-end multi-agent workflow in mock mode."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("DATABASE_URL", "sqlite:///./aisoft_demo.db")
os.environ.setdefault("LLM_MODE", "mock")
os.environ.setdefault("SANDBOX_MODE", "mock")
os.environ.setdefault("GITHUB_MODE", "mock")
os.environ.setdefault("WORKFLOW_DISPATCH_MODE", "inline")

from app.database import SessionLocal, engine
from app.models import Base
from app.models.enums import ApprovalStatus, UserRole
from app.models.user import Organization, User
from app.schemas.domain import ApprovalDecisionRequest
from app.schemas.project import ProjectCreate
from app.schemas.workflow import WorkflowStartRequest
from app.security.auth import hash_password
from app.services.platform_services import ApprovalService, ProjectService, WorkflowService


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        org = Organization(name="Demo Engineering", slug="demo-engineering")
        db.add(org)
        db.flush()
        user = User(
            organization_id=org.id,
            email="demo@aisoft.dev",
            full_name="Principal Demo Engineer",
            hashed_password=hash_password("DemoPass123!"),
            role=UserRole.ADMIN,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        project = ProjectService.create_project(
            db,
            user,
            ProjectCreate(
                name="NovaMart E-Commerce",
                description="Full-stack e-commerce platform with Stripe & PostgreSQL",
                requirements_text=(
                    "Build a complete e-commerce application with user authentication, "
                    "product catalog, shopping cart, Stripe payment integration, "
                    "order management, admin dashboard, PostgreSQL database, and responsive UI."
                ),
                target_repo="novamart/platform",
            ),
        )
        print(f"[1] Created project: {project.name} ({project.id})")

        wf = WorkflowService.start_workflow(
            db,
            SessionLocal,
            user,
            WorkflowStartRequest(project_id=project.id, auto_approve_clarifications=True),
        )
        print(f"[2] Workflow paused at HITL gate: stage={wf.current_stage.value}, status={wf.status.value}")

        from app.models.approval import Approval

        pending = db.query(Approval).filter(Approval.workflow_id == wf.id).first()
        ApprovalService.decide_approval(
            db,
            SessionLocal,
            user,
            pending.id,
            ApprovalDecisionRequest(decision=ApprovalStatus.APPROVED, comment="Approved in demo."),
        )
        db.refresh(wf)
        print(f"[3] Workflow completed after approval: stage={wf.current_stage.value}, status={wf.status.value}")


if __name__ == "__main__":
    main()
