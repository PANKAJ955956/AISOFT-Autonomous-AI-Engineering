"""AgentDefinition and AgentExecution ORM models."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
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
from app.models.enums import AgentExecutionStatus, AgentRole

if TYPE_CHECKING:
    from app.models.workflow import Workflow


class AgentDefinition(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "agent_definitions"

    role: Mapped[AgentRole] = mapped_column(
        SAEnum(AgentRole, name="agent_role"), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), default="v1.0.0", nullable=False)
    model_provider: Mapped[str] = mapped_column(String(40), default="openai", nullable=False)
    model_name: Mapped[str] = mapped_column(String(80), default="gpt-4o-mini", nullable=False)
    allowed_tools: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AgentExecution(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "agent_executions"
    __table_args__ = (
        Index("ix_agent_exec_workflow_status", "workflow_id", "status"),
        Index("ix_agent_exec_org_role", "organization_id", "agent_role"),
    )

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[str | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True
    )
    agent_role: Mapped[AgentRole] = mapped_column(
        SAEnum(AgentRole, name="agent_exec_role"), nullable=False
    )
    stage: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[AgentExecutionStatus] = mapped_column(
        SAEnum(AgentExecutionStatus, name="agent_execution_status"),
        default=AgentExecutionStatus.QUEUED,
        nullable=False,
    )
    input_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    workflow: Mapped["Workflow"] = relationship("Workflow", back_populates="executions")
