"""Human-in-the-loop approval helpers for LangGraph interrupts."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.approval import Approval
from app.models.enums import ApprovalStatus, ApprovalType, ProjectStatus, WorkflowStage, WorkflowStatus
from app.models.project import Project
from app.models.workflow import Workflow
from app.observability.events import event_bus


def create_pending_approval(
    db: Session,
    *,
    workflow: Workflow,
    approval_type: ApprovalType,
    stage: str,
    title: str,
    description: str,
    payload: dict[str, Any],
    requested_by_agent: str = "manager",
) -> Approval:
    """Create or reuse an open Approval checkpoint and pause workflow status."""
    existing = (
        db.query(Approval)
        .filter(
            Approval.workflow_id == workflow.id,
            Approval.approval_type == approval_type,
            Approval.status == ApprovalStatus.PENDING,
        )
        .first()
    )
    if existing:
        return existing

    approval = Approval(
        organization_id=workflow.organization_id,
        project_id=workflow.project_id,
        workflow_id=workflow.id,
        approval_type=approval_type,
        stage=stage,
        title=title,
        description=description,
        payload_json=payload,
        status=ApprovalStatus.PENDING,
        requested_by_agent=requested_by_agent,
    )
    db.add(approval)
    workflow.status = WorkflowStatus.WAITING_APPROVAL
    workflow.current_stage = WorkflowStage(stage)
    project = db.query(Project).filter(Project.id == workflow.project_id).first()
    if project:
        project.status = ProjectStatus.WAITING_APPROVAL
    db.commit()
    db.refresh(approval)

    event_bus.publish(
        workflow.id,
        "approval_requested",
        {
            "approval_id": approval.id,
            "approval_type": approval_type.value,
            "stage": stage,
            "title": title,
            "requested_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    return approval
