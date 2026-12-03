"""Artifact ORM model for generated code, specs, configs, and reports."""

from typing import TYPE_CHECKING

from sqlalchemy import Enum as SAEnum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.enums import AgentRole, ArtifactType

if TYPE_CHECKING:
    from app.models.project import Project


class Artifact(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "artifacts"
    __table_args__ = (
        Index("ix_artifacts_project_path", "project_id", "file_path"),
        Index("ix_artifacts_workflow_type", "workflow_id", "artifact_type"),
    )

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[str | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_agent: Mapped[AgentRole] = mapped_column(
        SAEnum(AgentRole, name="artifact_agent_role"), nullable=False
    )
    file_path: Mapped[str] = mapped_column(String(320), nullable=False)
    artifact_type: Mapped[ArtifactType] = mapped_column(
        SAEnum(ArtifactType, name="artifact_type"), nullable=False
    )
    language: Mapped[str] = mapped_column(String(40), default="text", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)

    project: Mapped["Project"] = relationship("Project", back_populates="artifacts")
