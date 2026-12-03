"""Project request and response schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import ProjectStatus


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    description: str = Field(min_length=5, max_length=4000)
    requirements_text: str = Field(min_length=10, max_length=25000)
    target_repo: str | None = Field(default=None, max_length=255)
    config_json: dict[str, Any] = Field(default_factory=dict)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, min_length=5, max_length=4000)
    requirements_text: str | None = Field(default=None, min_length=10, max_length=25000)
    clarification_answers: dict[str, str] | None = None
    target_repo: str | None = None


class ProjectResponse(BaseModel):
    id: str
    organization_id: str
    owner_id: str | None
    name: str
    description: str
    requirements_text: str
    clarification_answers: dict[str, Any]
    prd_markdown: str | None
    tech_spec_markdown: str | None
    architecture_markdown: str | None
    status: ProjectStatus
    target_repo: str | None
    config_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
