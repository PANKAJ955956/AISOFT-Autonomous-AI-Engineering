"""GitHubRepository and PullRequest ORM models."""

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class GitHubRepository(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "github_repositories"
    __table_args__ = (
        Index("ix_github_repo_org_full", "organization_id", "owner", "repo_name", unique=True),
    )

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    owner: Mapped[str] = mapped_column(String(120), nullable=False)
    repo_name: Mapped[str] = mapped_column(String(120), nullable=False)
    default_branch: Mapped[str] = mapped_column(String(100), default="main", nullable=False)
    encrypted_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_connected: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PullRequest(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "pull_requests"
    __table_args__ = (Index("ix_pr_org_workflow", "organization_id", "workflow_id"),)

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str | None] = mapped_column(
        ForeignKey("github_repositories.id", ondelete="SET NULL"), nullable=True
    )
    repo_full_name: Mapped[str] = mapped_column(String(240), nullable=False)
    branch_name: Mapped[str] = mapped_column(String(160), nullable=False)
    base_branch: Mapped[str] = mapped_column(String(100), default="main", nullable=False)
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    pr_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    pr_url: Mapped[str] = mapped_column(String(400), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="open", nullable=False)
    review_status: Mapped[str] = mapped_column(String(40), default="awaiting_human_merge", nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
