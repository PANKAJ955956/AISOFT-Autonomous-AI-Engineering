"""Centralized observability service for metrics, audit events, and model cost tracking."""

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.agent import AgentExecution
from app.models.enums import WorkflowStatus
from app.models.observability import AuditEvent, ModelUsageRecord
from app.models.project import Project
from app.models.workflow import Workflow


class ObservabilityService:
    """Persists audit trails, token/cost usage, and computes dashboard KPIs."""

    @staticmethod
    def record_audit_event(
        db: Session,
        organization_id: str,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        user_id: str | None = None,
        workflow_id: str | None = None,
        details: dict[str, Any] | None = None,
        ip_address: str | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            organization_id=organization_id,
            user_id=user_id,
            workflow_id=workflow_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=details or {},
            ip_address=ip_address,
        )
        db.add(event)
        db.flush()
        return event

    @staticmethod
    def record_model_usage(
        db: Session,
        organization_id: str,
        workflow_id: str | None,
        agent_execution_id: str | None,
        provider: str,
        model_name: str,
        prompt_tokens: int,
        completion_tokens: int,
        estimated_cost_usd: float,
        latency_ms: int,
        is_mock: bool,
    ) -> ModelUsageRecord:
        record = ModelUsageRecord(
            organization_id=organization_id,
            workflow_id=workflow_id,
            agent_execution_id=agent_execution_id,
            provider=provider,
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            estimated_cost_usd=estimated_cost_usd,
            latency_ms=latency_ms,
            is_mock=is_mock,
        )
        db.add(record)
        db.flush()
        return record

    @staticmethod
    def get_dashboard_metrics(db: Session, organization_id: str) -> dict[str, Any]:
        total_projects = (
            db.query(func.count(Project.id))
            .filter(Project.organization_id == organization_id)
            .scalar()
            or 0
        )
        workflows = db.query(Workflow).filter(Workflow.organization_id == organization_id).all()
        active_workflows = sum(
            1
            for w in workflows
            if w.status in (WorkflowStatus.RUNNING, WorkflowStatus.PENDING, WorkflowStatus.WAITING_APPROVAL)
        )
        completed_workflows = sum(1 for w in workflows if w.status == WorkflowStatus.COMPLETED)
        failed_workflows = sum(1 for w in workflows if w.status == WorkflowStatus.FAILED)
        total_cost_usd = round(sum(w.total_cost_usd for w in workflows), 6)
        total_tokens = sum(w.total_tokens for w in workflows)

        exec_rows = (
            db.query(
                AgentExecution.agent_role,
                func.count(AgentExecution.id),
                func.coalesce(func.sum(AgentExecution.cost_usd), 0.0),
                func.coalesce(func.avg(AgentExecution.duration_ms), 0.0),
            )
            .filter(AgentExecution.organization_id == organization_id)
            .group_by(AgentExecution.agent_role)
            .all()
        )
        agent_utilization = [
            {
                "agent_role": row[0].value if hasattr(row[0], "value") else str(row[0]),
                "executions": int(row[1]),
                "total_cost_usd": round(float(row[2]), 6),
                "avg_duration_ms": round(float(row[3]), 1),
            }
            for row in exec_rows
        ]

        recent_events = (
            db.query(AuditEvent)
            .filter(AuditEvent.organization_id == organization_id)
            .order_by(AuditEvent.created_at.desc())
            .limit(15)
            .all()
        )

        return {
            "total_projects": total_projects,
            "active_workflows": active_workflows,
            "completed_workflows": completed_workflows,
            "failed_workflows": failed_workflows,
            "total_cost_usd": total_cost_usd,
            "total_tokens": total_tokens,
            "agent_utilization": agent_utilization,
            "recent_activity": [
                {
                    "id": e.id,
                    "action": e.action,
                    "resource_type": e.resource_type,
                    "resource_id": e.resource_id,
                    "workflow_id": e.workflow_id,
                    "details": e.details_json,
                    "created_at": e.created_at.isoformat(),
                }
                for e in recent_events
            ],
        }
