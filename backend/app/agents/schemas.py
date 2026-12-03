"""Typed Pydantic input and output schemas for every specialist agent."""

from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import AgentRole


class GeneratedFileSpec(BaseModel):
    file_path: str
    language: str = "text"
    artifact_type: str = "backend_code"
    content: str


class ProductOutput(BaseModel):
    summary: str
    needs_clarification: bool = False
    clarification_questions: list[str] = Field(default_factory=list)
    user_stories: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    prd_markdown: str


class ArchitectOutput(BaseModel):
    summary: str
    tech_stack: dict[str, str] = Field(default_factory=dict)
    service_boundaries: list[str] = Field(default_factory=list)
    api_contracts: list[dict[str, Any]] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    architecture_markdown: str


class PlannedTaskSpec(BaseModel):
    key: str
    title: str
    description: str
    assigned_agent: AgentRole
    priority: str = "medium"
    depends_on: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)


class ManagerPlanOutput(BaseModel):
    summary: str
    tasks: list[PlannedTaskSpec] = Field(default_factory=list)


class CodeGenerationOutput(BaseModel):
    summary: str
    files: list[GeneratedFileSpec] = Field(default_factory=list)


class SecurityFindingSpec(BaseModel):
    title: str
    severity: str
    category: str
    file_path: str
    line_number: int | None = None
    description: str
    remediation: str


class SecurityAuditOutput(BaseModel):
    summary: str
    findings: list[SecurityFindingSpec] = Field(default_factory=list)
    report_markdown: str


class CodeReviewOutput(BaseModel):
    summary: str
    approved: bool
    comments: list[str] = Field(default_factory=list)
    review_markdown: str
