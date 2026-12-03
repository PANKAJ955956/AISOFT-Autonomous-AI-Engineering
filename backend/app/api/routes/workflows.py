"""Workflow orchestration, checkpoint inspection, and SSE live streaming routes."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.dependencies import get_current_user, require_roles
from app.models.enums import UserRole
from app.models.user import User
from app.models.workflow import WorkflowCheckpoint
from app.observability.events import event_bus
from app.schemas.workflow import CheckpointResponse, WorkflowResponse, WorkflowStartRequest
from app.services.platform_services import WorkflowService

router = APIRouter(prefix="/workflows", tags=["Workflows"])


@router.post("", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
def start_workflow(
    payload: WorkflowStartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
) -> WorkflowResponse:
    wf = WorkflowService.start_workflow(db, SessionLocal, current_user, payload)
    return WorkflowResponse.model_validate(wf)


@router.get("", response_model=list[WorkflowResponse])
def list_workflows(
    project_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[WorkflowResponse]:
    rows = WorkflowService.list_workflows(db, current_user.organization_id, project_id=project_id)
    return [WorkflowResponse.model_validate(r) for r in rows]


@router.get("/stream/all")
async def stream_all_workflows(current_user: User = Depends(get_current_user)):
    return StreamingResponse(event_bus.subscribe("*"), media_type="text/event-stream")


@router.get("/{workflow_id}", response_model=WorkflowResponse)
def get_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkflowResponse:
    wf = WorkflowService.get_workflow(db, current_user.organization_id, workflow_id)
    return WorkflowResponse.model_validate(wf)


@router.get("/{workflow_id}/checkpoints", response_model=list[CheckpointResponse])
def list_checkpoints(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CheckpointResponse]:
    wf = WorkflowService.get_workflow(db, current_user.organization_id, workflow_id)
    rows = (
        db.query(WorkflowCheckpoint)
        .filter(WorkflowCheckpoint.workflow_id == wf.id)
        .order_by(WorkflowCheckpoint.created_at.asc())
        .all()
    )
    return [CheckpointResponse.model_validate(r) for r in rows]


@router.get("/{workflow_id}/stream")
async def stream_workflow_events(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    WorkflowService.get_workflow(db, current_user.organization_id, workflow_id)
    return StreamingResponse(event_bus.subscribe(workflow_id), media_type="text/event-stream")
