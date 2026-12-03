"""Schemas for agents, tasks, artifacts, approvals, quality, github, and settings."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import (
    AgentExecutionStatus,
    AgentRole,
    ApprovalStatus,
    ApprovalType,
    ArtifactType,
    SeverityLevel,
    TaskPriority,
    TaskStatus,
)


class AgentDefinitionResponse(BaseModel):
    id: str
    role: AgentRole
    name: str
    description: str
    prompt_version: str
    model_provider: str
    model_name: str
    allowed_tools: list[str]
    is_active: bool

    model_config = {"from_attributes": True}


class AgentExecutionResponse(BaseModel):
    id: str
    workflow_id: str
    task_id: str | None
    agent_role: AgentRole
    stage: str
    status: AgentExecutionStatus
    input_summary: str | None
    output_summary: str | None
    error_message: str | None
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    duration_ms: int
    started_at: datetime | None
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class TaskResponse(BaseModel):
    id: str
    project_id: str
    workflow_id: str
    title: str
    description: str
    assigned_agent: AgentRole
    status: TaskStatus
    priority: TaskPriority
    acceptance_criteria: list[str]
    retry_count: int
    output_summary: str | None
    error_message: str | None
    depends_on: list[str] = Field(default_factory=list)
    created_at: datetime

    model_config = {"from_attributes": True}


class ArtifactResponse(BaseModel):
    id: str
    project_id: str
    workflow_id: str
    task_id: str | None
    created_by_agent: AgentRole
    file_path: str
    artifact_type: ArtifactType
    language: str
    content: str
    version: int
    checksum: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TestResultResponse(BaseModel):
    id: str
    workflow_id: str
    project_id: str
    suite_name: str
    framework: str
    passed: bool
    total_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    duration_ms: int
    stdout: str
    stderr: str
    is_simulated: bool
    sandbox_provider: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SecurityFindingResponse(BaseModel):
    id: str
    workflow_id: str
    project_id: str
    title: str
    severity: SeverityLevel
    category: str
    file_path: str
    line_number: int | None
    description: str
    remediation: str
    resolved: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalDecisionRequest(BaseModel):
    decision: ApprovalStatus
    comment: str | None = Field(default=None, max_length=2000)
    clarification_answers: dict[str, str] = Field(default_factory=dict)


class ApprovalResponse(BaseModel):
    id: str
    workflow_id: str
    project_id: str
    approval_type: ApprovalType
    stage: str
    title: str
    description: str
    payload_json: dict[str, Any]
    status: ApprovalStatus
    requested_by_agent: str
    decided_by_user_id: str | None
    decision_comment: str | None
    decided_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class GitHubConnectRequest(BaseModel):
    project_id: str | None = None
    owner: str = Field(min_length=1, max_length=120)
    repo_name: str = Field(min_length=1, max_length=120)
    default_branch: str = Field(default="main", max_length=100)
    access_token: str | None = None


class GitHubRepoResponse(BaseModel):
    id: str
    project_id: str | None
    owner: str
    repo_name: str
    default_branch: str
    is_connected: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class PullRequestResponse(BaseModel):
    id: str
    project_id: str
    workflow_id: str
    repo_full_name: str
    branch_name: str
    base_branch: str
    commit_sha: str
    pr_number: int
    pr_url: str
    title: str
    body: str
    status: str
    review_status: str
    is_simulated: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class PlatformSettingUpdate(BaseModel):
    llm_mode: str | None = Field(default=None, pattern="^(mock|live)$")
    default_provider: str | None = Field(default=None, pattern="^(openai|anthropic|gemini|mock)$")
    default_model: str | None = Field(default=None, max_length=80)
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    gemini_api_key: str | None = None
    sandbox_mode: str | None = Field(default=None, pattern="^(mock|e2b)$")
    e2b_api_key: str | None = None
    github_mode: str | None = Field(default=None, pattern="^(mock|live)$")
    max_retries: int | None = Field(default=None, ge=0, le=10)
    default_budget_usd: float | None = Field(default=None, gt=0.0, le=500.0)


class PlatformSettingResponse(BaseModel):
    llm_mode: str
    default_provider: str
    default_model: str
    openai_api_key_masked: str
    anthropic_api_key_masked: str
    gemini_api_key_masked: str
    sandbox_mode: str
    e2b_api_key_masked: str
    github_mode: str
    max_retries: int
    default_budget_usd: float
