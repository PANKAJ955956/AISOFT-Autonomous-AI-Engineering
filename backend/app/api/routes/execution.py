"""Agent registry, live executions, tasks, artifacts, quality, and approval routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.prompts import PROMPT_VERSIONS
from app.agents.registry import AGENT_CLASSES
from app.database import SessionLocal, get_db
from app.dependencies import get_current_user, require_roles
from app.models.agent import AgentExecution
from app.models.approval import Approval
from app.models.artifact import Artifact
from app.models.enums import UserRole
from app.models.quality import SecurityFinding, TestResult
from app.models.task import Task
from app.models.user import User
from app.schemas.domain import (
    AgentExecutionResponse,
    ApprovalDecisionRequest,
    ApprovalResponse,
    ArtifactResponse,
    SecurityFindingResponse,
    TaskResponse,
    TestResultResponse,
)
from app.services.platform_services import ApprovalService

agents_router = APIRouter(prefix="/agents", tags=["Agents"])
tasks_router = APIRouter(prefix="/tasks", tags=["Tasks"])
artifacts_router = APIRouter(prefix="/artifacts", tags=["Artifacts & Quality"])
approvals_router = APIRouter(prefix="/approvals", tags=["Approvals"])


@agents_router.get("")
def list_agent_definitions(current_user: User = Depends(get_current_user)) -> list[dict]:
    return [
        {
            "role": role.value,
            "name": cls.display_name,
            "description": cls.description,
            "prompt_version": PROMPT_VERSIONS[role],
            "allowed_tools": cls.allowed_tools,
        }
        for role, cls in AGENT_CLASSES.items()
    ]


@agents_router.get("/executions", response_model=list[AgentExecutionResponse])
def list_agent_executions(
    workflow_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AgentExecutionResponse]:
    q = db.query(AgentExecution).filter(AgentExecution.organization_id == current_user.organization_id)
    if workflow_id:
        q = q.filter(AgentExecution.workflow_id == workflow_id)
    rows = q.order_by(AgentExecution.created_at.desc()).limit(200).all()
    return [AgentExecutionResponse.model_validate(r) for r in rows]


@tasks_router.get("", response_model=list[TaskResponse])
def list_tasks(
    workflow_id: str | None = None,
    project_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TaskResponse]:
    q = db.query(Task).filter(Task.organization_id == current_user.organization_id)
    if workflow_id:
        q = q.filter(Task.workflow_id == workflow_id)
    if project_id:
        q = q.filter(Task.project_id == project_id)
    rows = q.order_by(Task.created_at.asc()).all()
    out: list[TaskResponse] = []
    for row in rows:
        item = TaskResponse.model_validate(row)
        item.depends_on = [d.depends_on_task_id for d in row.dependencies]
        out.append(item)
    return out


@artifacts_router.get("", response_model=list[ArtifactResponse])
def list_artifacts(
    workflow_id: str | None = None,
    project_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ArtifactResponse]:
    q = db.query(Artifact).filter(Artifact.organization_id == current_user.organization_id)
    if workflow_id:
        q = q.filter(Artifact.workflow_id == workflow_id)
    if project_id:
        q = q.filter(Artifact.project_id == project_id)
    rows = q.order_by(Artifact.file_path.asc(), Artifact.version.desc()).all()
    # Keep latest version per file_path when listing project workspace
    seen: set[str] = set()
    latest: list[ArtifactResponse] = []
    for r in rows:
        key = f"{r.project_id}:{r.file_path}"
        if key not in seen:
            seen.add(key)
            latest.append(ArtifactResponse.model_validate(r))
    return latest


@artifacts_router.get("/quality")
def get_quality_reports(
    workflow_id: str | None = None,
    project_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    tq = db.query(TestResult).filter(TestResult.organization_id == current_user.organization_id)
    sq = db.query(SecurityFinding).filter(
        SecurityFinding.organization_id == current_user.organization_id
    )
    if workflow_id:
        tq = tq.filter(TestResult.workflow_id == workflow_id)
        sq = sq.filter(SecurityFinding.workflow_id == workflow_id)
    if project_id:
        tq = tq.filter(TestResult.project_id == project_id)
        sq = sq.filter(SecurityFinding.project_id == project_id)
    tests = [TestResultResponse.model_validate(r).model_dump() for r in tq.order_by(TestResult.created_at.desc()).all()]
    findings = [SecurityFindingResponse.model_validate(r).model_dump() for r in sq.order_by(SecurityFinding.created_at.desc()).all()]
    return {"test_results": tests, "security_findings": findings}


@approvals_router.get("", response_model=list[ApprovalResponse])
def list_approvals(
    workflow_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ApprovalResponse]:
    q = db.query(Approval).filter(Approval.organization_id == current_user.organization_id)
    if workflow_id:
        q = q.filter(Approval.workflow_id == workflow_id)
    rows = q.order_by(Approval.created_at.desc()).all()
    return [ApprovalResponse.model_validate(r) for r in rows]


@approvals_router.post("/{approval_id}/decide", response_model=ApprovalResponse)
def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER, UserRole.REVIEWER)),
) -> ApprovalResponse:
    row = ApprovalService.decide_approval(db, SessionLocal, current_user, approval_id, payload)
    return ApprovalResponse.model_validate(row)
