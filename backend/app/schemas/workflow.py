"""Workflow execution, checkpoint, and control schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import WorkflowStage, WorkflowStatus


class WorkflowStartRequest(BaseModel):
    project_id: str
    max_retries: int | None = Field(default=None, ge=0, le=10)
    budget_limit_usd: float | None = Field(default=None, gt=0.0, le=500.0)
    auto_approve_clarifications: bool = False


class WorkflowResumeRequest(BaseModel):
    clarification_answers: dict[str, str] = Field(default_factory=dict)
    comment: str | None = None


class WorkflowResponse(BaseModel):
    id: str
    organization_id: str
    project_id: str
    thread_id: str
    status: WorkflowStatus
    current_stage: WorkflowStage
    retry_count: int
    max_retries: int
    budget_limit_usd: float
    total_cost_usd: float
    total_tokens: int
    celery_task_id: str | None
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None
    state_summary_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CheckpointResponse(BaseModel):
    id: str
    workflow_id: str
    thread_id: str
    checkpoint_id: str
    parent_checkpoint_id: str | None
    stage: str
    metadata_json: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}
