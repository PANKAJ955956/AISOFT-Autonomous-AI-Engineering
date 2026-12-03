"""Service layer for projects, workflows, approvals, and settings with strict tenant isolation."""

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.models.approval import Approval
from app.models.enums import ApprovalStatus, WorkflowStage, WorkflowStatus
from app.models.observability import PlatformSetting
from app.models.project import Project
from app.models.user import User
from app.models.workflow import Workflow
from app.observability.metrics import ObservabilityService
from app.schemas.domain import ApprovalDecisionRequest, PlatformSettingUpdate
from app.schemas.project import ProjectCreate, ProjectUpdate
from app.schemas.workflow import WorkflowStartRequest
from app.security.encryption import SecretCipher, mask_secret
from app.services.workflow_runner import resume_workflow_graph, run_workflow_graph


class ProjectService:
    @staticmethod
    def create_project(db: Session, user: User, data: ProjectCreate) -> Project:
        project = Project(
            organization_id=user.organization_id,
            owner_id=user.id,
            name=data.name,
            description=data.description,
            requirements_text=data.requirements_text,
            target_repo=data.target_repo,
            config_json=data.config_json,
        )
        db.add(project)
        db.flush()
        ObservabilityService.record_audit_event(
            db,
            organization_id=user.organization_id,
            user_id=user.id,
            action="project.created",
            resource_type="project",
            resource_id=project.id,
            details={"name": project.name},
        )
        db.commit()
        db.refresh(project)
        return project

    @staticmethod
    def list_projects(db: Session, organization_id: str) -> list[Project]:
        return (
            db.query(Project)
            .filter(Project.organization_id == organization_id)
            .order_by(Project.created_at.desc())
            .all()
        )

    @staticmethod
    def get_project(db: Session, organization_id: str, project_id: str) -> Project:
        project = (
            db.query(Project)
            .filter(Project.id == project_id, Project.organization_id == organization_id)
            .first()
        )
        if not project:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
        return project

    @staticmethod
    def update_project(db: Session, user: User, project_id: str, data: ProjectUpdate) -> Project:
        project = ProjectService.get_project(db, user.organization_id, project_id)
        for field_name, val in data.model_dump(exclude_unset=True).items():
            setattr(project, field_name, val)
        db.commit()
        db.refresh(project)
        return project


class WorkflowService:
    @staticmethod
    def start_workflow(
        db: Session,
        session_factory: sessionmaker[Session],
        user: User,
        req: WorkflowStartRequest,
    ) -> Workflow:
        settings = get_settings()
        project = ProjectService.get_project(db, user.organization_id, req.project_id)
        org_setting = (
            db.query(PlatformSetting)
            .filter(PlatformSetting.organization_id == user.organization_id)
            .first()
        )
        max_retries = (
            req.max_retries
            if req.max_retries is not None
            else (org_setting.max_retries if org_setting else settings.default_max_retries)
        )
        budget = (
            req.budget_limit_usd
            if req.budget_limit_usd is not None
            else (org_setting.default_budget_usd if org_setting else settings.default_budget_limit_usd)
        )
        workflow = Workflow(
            organization_id=user.organization_id,
            project_id=project.id,
            thread_id=f"wf-{uuid4().hex}",
            status=WorkflowStatus.PENDING,
            current_stage=WorkflowStage.REQUIREMENTS_ANALYSIS,
            max_retries=max_retries,
            budget_limit_usd=budget,
        )
        db.add(workflow)
        db.flush()
        ObservabilityService.record_audit_event(
            db,
            organization_id=user.organization_id,
            user_id=user.id,
            workflow_id=workflow.id,
            action="workflow.started",
            resource_type="workflow",
            resource_id=workflow.id,
            details={"project_id": project.id, "dispatch_mode": settings.workflow_dispatch_mode},
        )
        db.commit()
        db.refresh(workflow)

        if settings.workflow_dispatch_mode == "celery":
            from app.workers.tasks import execute_workflow_task

            async_res = execute_workflow_task.delay(workflow.id, req.auto_approve_clarifications)
            workflow.celery_task_id = async_res.id
            db.commit()
        else:
            run_workflow_graph(
                session_factory=session_factory,
                workflow_id=workflow.id,
                auto_approve_clarifications=req.auto_approve_clarifications,
            )

        db.expire_all()
        return db.query(Workflow).filter(Workflow.id == workflow.id).first()

    @staticmethod
    def get_workflow(db: Session, organization_id: str, workflow_id: str) -> Workflow:
        wf = (
            db.query(Workflow)
            .filter(Workflow.id == workflow_id, Workflow.organization_id == organization_id)
            .first()
        )
        if not wf:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")
        return wf

    @staticmethod
    def list_workflows(db: Session, organization_id: str, project_id: str | None = None) -> list[Workflow]:
        q = db.query(Workflow).filter(Workflow.organization_id == organization_id)
        if project_id:
            q = q.filter(Workflow.project_id == project_id)
        return q.order_by(Workflow.created_at.desc()).all()


class ApprovalService:
    @staticmethod
    def decide_approval(
        db: Session,
        session_factory: sessionmaker[Session],
        user: User,
        approval_id: str,
        req: ApprovalDecisionRequest,
    ) -> Approval:
        settings = get_settings()
        approval = (
            db.query(Approval)
            .filter(Approval.id == approval_id, Approval.organization_id == user.organization_id)
            .first()
        )
        if not approval:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval not found.")
        if approval.status != ApprovalStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Approval already decided with status '{approval.status.value}'.",
            )

        approval.status = req.decision
        approval.decided_by_user_id = user.id
        approval.decision_comment = req.comment
        approval.decided_at = datetime.now(timezone.utc)
        ObservabilityService.record_audit_event(
            db,
            organization_id=user.organization_id,
            user_id=user.id,
            workflow_id=approval.workflow_id,
            action="approval.decided",
            resource_type="approval",
            resource_id=approval.id,
            details={"decision": req.decision.value, "stage": approval.stage},
        )
        db.commit()
        db.refresh(approval)

        resume_payload = {
            "decision": req.decision.value,
            "comment": req.comment or "",
            "clarification_answers": req.clarification_answers,
        }
        if settings.workflow_dispatch_mode == "celery":
            from app.workers.tasks import resume_workflow_task

            resume_workflow_task.delay(approval.workflow_id, resume_payload)
        else:
            resume_workflow_graph(
                session_factory=session_factory,
                workflow_id=approval.workflow_id,
                resume_payload=resume_payload,
            )

        db.expire_all()
        return db.query(Approval).filter(Approval.id == approval.id).first()


class SettingsService:
    @staticmethod
    def get_or_create(db: Session, organization_id: str) -> PlatformSetting:
        row = (
            db.query(PlatformSetting)
            .filter(PlatformSetting.organization_id == organization_id)
            .first()
        )
        if not row:
            cfg = get_settings()
            row = PlatformSetting(
                organization_id=organization_id,
                llm_mode=cfg.llm_mode,
                default_provider=cfg.default_llm_provider,
                default_model=cfg.default_llm_model,
                sandbox_mode=cfg.sandbox_mode,
                github_mode=cfg.github_mode,
                max_retries=cfg.default_max_retries,
                default_budget_usd=cfg.default_budget_limit_usd,
            )
            db.add(row)
            db.commit()
            db.refresh(row)
        return row

    @staticmethod
    def to_response(row: PlatformSetting) -> dict:
        cipher = SecretCipher()
        return {
            "llm_mode": row.llm_mode,
            "default_provider": row.default_provider,
            "default_model": row.default_model,
            "openai_api_key_masked": mask_secret(cipher.decrypt(row.encrypted_openai_key)),
            "anthropic_api_key_masked": mask_secret(cipher.decrypt(row.encrypted_anthropic_key)),
            "gemini_api_key_masked": mask_secret(cipher.decrypt(row.encrypted_gemini_key)),
            "sandbox_mode": row.sandbox_mode,
            "e2b_api_key_masked": mask_secret(cipher.decrypt(row.encrypted_e2b_key)),
            "github_mode": row.github_mode,
            "max_retries": row.max_retries,
            "default_budget_usd": row.default_budget_usd,
        }

    @staticmethod
    def update(db: Session, user: User, patch: PlatformSettingUpdate) -> dict:
        row = SettingsService.get_or_create(db, user.organization_id)
        cipher = SecretCipher()
        data = patch.model_dump(exclude_unset=True)
        secret_map = {
            "openai_api_key": "encrypted_openai_key",
            "anthropic_api_key": "encrypted_anthropic_key",
            "gemini_api_key": "encrypted_gemini_key",
            "e2b_api_key": "encrypted_e2b_key",
        }
        for k, col in secret_map.items():
            if k in data and data[k]:
                setattr(row, col, cipher.encrypt(data.pop(k)))
            elif k in data:
                data.pop(k)
        for k, v in data.items():
            setattr(row, k, v)
        ObservabilityService.record_audit_event(
            db,
            organization_id=user.organization_id,
            user_id=user.id,
            action="settings.updated",
            resource_type="platform_setting",
            resource_id=row.id,
            details={"fields": list(data.keys())},
        )
        db.commit()
        db.refresh(row)
        return SettingsService.to_response(row)
