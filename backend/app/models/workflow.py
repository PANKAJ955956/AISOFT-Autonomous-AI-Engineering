"""Workflow and WorkflowCheckpoint models for durable resumable orchestration."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.enums import WorkflowStage, WorkflowStatus

if TYPE_CHECKING:
    from app.models.agent import AgentExecution
    from app.models.approval import Approval
    from app.models.project import Project


class Workflow(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "workflows"
    __table_args__ = (
        Index("ix_workflows_org_status", "organization_id", "status"),
        Index("ix_workflows_project_created", "project_id", "created_at"),
    )

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    thread_id: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    status: Mapped[WorkflowStatus] = mapped_column(
        SAEnum(WorkflowStatus, name="workflow_status"),
        default=WorkflowStatus.PENDING,
        nullable=False,
    )
    current_stage: Mapped[WorkflowStage] = mapped_column(
        SAEnum(WorkflowStage, name="workflow_stage"),
        default=WorkflowStage.REQUIREMENTS_ANALYSIS,
        nullable=False,
    )
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    budget_limit_usd: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    total_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    celery_task_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    state_summary_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    project: Mapped["Project"] = relationship("Project", back_populates="workflows")
    checkpoints: Mapped[list["WorkflowCheckpoint"]] = relationship(
        "WorkflowCheckpoint", back_populates="workflow", cascade="all, delete-orphan"
    )
    executions: Mapped[list["AgentExecution"]] = relationship(
        "AgentExecution", back_populates="workflow", cascade="all, delete-orphan"
    )
    approvals: Mapped[list["Approval"]] = relationship(
        "Approval", back_populates="workflow", cascade="all, delete-orphan"
    )


class WorkflowCheckpoint(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "workflow_checkpoints"
    __table_args__ = (
        Index("ix_checkpoints_thread_created", "thread_id", "created_at"),
    )

    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    thread_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    checkpoint_ns: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    checkpoint_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    parent_checkpoint_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    stage: Mapped[str] = mapped_column(String(80), nullable=False)
    state_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    workflow: Mapped["Workflow"] = relationship("Workflow", back_populates="checkpoints")
