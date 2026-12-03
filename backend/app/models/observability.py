"""AuditEvent, ModelUsageRecord, and PlatformSetting ORM models."""

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class AuditEvent(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_org_created", "organization_id", "created_at"),)

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    workflow_id: Mapped[str | None] = mapped_column(
        ForeignKey("workflows.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ModelUsageRecord(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "model_usage_records"
    __table_args__ = (
        Index("ix_model_usage_org_workflow", "organization_id", "workflow_id"),
    )

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_id: Mapped[str | None] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), nullable=True, index=True
    )
    agent_execution_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_executions.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PlatformSetting(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "platform_settings"

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    llm_mode: Mapped[str] = mapped_column(String(20), default="mock", nullable=False)
    default_provider: Mapped[str] = mapped_column(String(40), default="openai", nullable=False)
    default_model: Mapped[str] = mapped_column(String(80), default="gpt-4o-mini", nullable=False)
    encrypted_openai_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_anthropic_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_gemini_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    sandbox_mode: Mapped[str] = mapped_column(String(20), default="mock", nullable=False)
    encrypted_e2b_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    github_mode: Mapped[str] = mapped_column(String(20), default="mock", nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    default_budget_usd: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
