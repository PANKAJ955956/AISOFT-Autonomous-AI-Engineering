"""GitHub repository connection, PR management, settings, metrics, and health routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.models.enums import UserRole
from app.models.github import GitHubRepository, PullRequest
from app.models.user import User
from app.observability.metrics import ObservabilityService
from app.schemas.domain import (
    GitHubConnectRequest,
    GitHubRepoResponse,
    PlatformSettingResponse,
    PlatformSettingUpdate,
    PullRequestResponse,
)
from app.security.encryption import SecretCipher
from app.services.platform_services import SettingsService

github_router = APIRouter(prefix="/github", tags=["GitHub"])
settings_router = APIRouter(prefix="/settings", tags=["Settings"])
metrics_router = APIRouter(prefix="/metrics", tags=["Metrics"])
health_router = APIRouter(tags=["Health"])


@github_router.post("/connect", response_model=GitHubRepoResponse, status_code=status.HTTP_201_CREATED)
def connect_repository(
    payload: GitHubConnectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
) -> GitHubRepoResponse:
    cipher = SecretCipher()
    existing = (
        db.query(GitHubRepository)
        .filter(
            GitHubRepository.organization_id == current_user.organization_id,
            GitHubRepository.owner == payload.owner,
            GitHubRepository.repo_name == payload.repo_name,
        )
        .first()
    )
    if existing:
        existing.project_id = payload.project_id or existing.project_id
        existing.default_branch = payload.default_branch
        if payload.access_token:
            existing.encrypted_token = cipher.encrypt(payload.access_token)
        existing.is_connected = True
        db.commit()
        db.refresh(existing)
        return GitHubRepoResponse.model_validate(existing)

    repo = GitHubRepository(
        organization_id=current_user.organization_id,
        project_id=payload.project_id,
        owner=payload.owner,
        repo_name=payload.repo_name,
        default_branch=payload.default_branch,
        encrypted_token=cipher.encrypt(payload.access_token),
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)
    return GitHubRepoResponse.model_validate(repo)


@github_router.get("/repos", response_model=list[GitHubRepoResponse])
def list_repositories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[GitHubRepoResponse]:
    rows = (
        db.query(GitHubRepository)
        .filter(GitHubRepository.organization_id == current_user.organization_id)
        .order_by(GitHubRepository.created_at.desc())
        .all()
    )
    return [GitHubRepoResponse.model_validate(r) for r in rows]


@github_router.get("/pull-requests", response_model=list[PullRequestResponse])
def list_pull_requests(
    project_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PullRequestResponse]:
    q = db.query(PullRequest).filter(PullRequest.organization_id == current_user.organization_id)
    if project_id:
        q = q.filter(PullRequest.project_id == project_id)
    rows = q.order_by(PullRequest.created_at.desc()).all()
    return [PullRequestResponse.model_validate(r) for r in rows]


@github_router.post("/pull-requests/{pr_id}/approve-merge", response_model=PullRequestResponse)
def approve_pr_merge(
    pr_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.REVIEWER)),
) -> PullRequestResponse:
    pr = (
        db.query(PullRequest)
        .filter(PullRequest.id == pr_id, PullRequest.organization_id == current_user.organization_id)
        .first()
    )
    if not pr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pull request not found.")
    pr.review_status = "approved_for_merge"
    ObservabilityService.record_audit_event(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        workflow_id=pr.workflow_id,
        action="github.pr_merge_approved",
        resource_type="pull_request",
        resource_id=pr.id,
        details={"pr_number": pr.pr_number, "is_simulated": pr.is_simulated},
    )
    db.commit()
    db.refresh(pr)
    return PullRequestResponse.model_validate(pr)


@settings_router.get("", response_model=PlatformSettingResponse)
def get_platform_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PlatformSettingResponse:
    row = SettingsService.get_or_create(db, current_user.organization_id)
    return PlatformSettingResponse(**SettingsService.to_response(row))


@settings_router.put("", response_model=PlatformSettingResponse)
def update_platform_settings(
    payload: PlatformSettingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEER)),
) -> PlatformSettingResponse:
    updated = SettingsService.update(db, current_user, payload)
    return PlatformSettingResponse(**updated)


@metrics_router.get("/dashboard")
def dashboard_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return ObservabilityService.get_dashboard_metrics(db, current_user.organization_id)


@health_router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    cfg = get_settings()
    db.execute(text("SELECT 1"))
    return {
        "status": "healthy",
        "app_env": cfg.app_env,
        "llm_mode": cfg.llm_mode,
        "sandbox_mode": cfg.sandbox_mode,
        "sandbox_real_execution_available": bool(cfg.sandbox_mode == "e2b" and cfg.e2b_api_key),
        "github_mode": cfg.github_mode,
        "workflow_dispatch_mode": cfg.workflow_dispatch_mode,
    }
