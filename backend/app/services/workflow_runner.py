"""Graph runner functions shared by Celery workers and inline execution mode."""

from datetime import datetime, timezone
from typing import Any

from langgraph.types import Command
from sqlalchemy.orm import Session, sessionmaker

from app.models.enums import ProjectStatus, WorkflowStage, WorkflowStatus
from app.models.project import Project
from app.models.workflow import Workflow
from app.observability.events import event_bus
from app.orchestration.graph import build_engineering_graph


def run_workflow_graph(
    *,
    session_factory: sessionmaker[Session],
    workflow_id: str,
    auto_approve_clarifications: bool = False,
) -> dict[str, Any]:
    """Start a new LangGraph execution from initial state."""
    with session_factory() as db:
        wf = db.query(Workflow).filter(Workflow.id == workflow_id).first()
        if not wf:
            raise ValueError(f"Workflow not found: {workflow_id}")
        project = db.query(Project).filter(Project.id == wf.project_id).first()
        if not project:
            raise ValueError(f"Project not found: {wf.project_id}")

        initial_state = {
            "workflow_id": wf.id,
            "organization_id": wf.organization_id,
            "project_id": project.id,
            "project_name": project.name,
            "requirements_text": project.requirements_text,
            "clarification_answers": dict(project.clarification_answers or {}),
            "auto_approve_clarifications": auto_approve_clarifications,
            "max_retries": wf.max_retries,
            "retry_count": wf.retry_count,
            "budget_limit_usd": wf.budget_limit_usd,
            "total_cost_usd": wf.total_cost_usd,
            "total_tokens": wf.total_tokens,
            "files": {},
            "simulate_bug_once": bool((project.config_json or {}).get("simulate_bug_once", False)),
        }
        thread_id = wf.thread_id

    graph = build_engineering_graph(session_factory)
    try:
        result = graph.invoke(
            initial_state,
            config={"configurable": {"thread_id": thread_id}},
        )
        return {"workflow_id": workflow_id, "stage": result.get("current_stage"), "interrupted": "__interrupt__" in result}
    except Exception as exc:
        _mark_runner_failure(session_factory, workflow_id, str(exc))
        raise


def resume_workflow_graph(
    *,
    session_factory: sessionmaker[Session],
    workflow_id: str,
    resume_payload: dict[str, Any],
) -> dict[str, Any]:
    """Resume an interrupted LangGraph workflow from its persisted SQL checkpoint."""
    with session_factory() as db:
        wf = db.query(Workflow).filter(Workflow.id == workflow_id).first()
        if not wf:
            raise ValueError(f"Workflow not found: {workflow_id}")
        thread_id = wf.thread_id

    graph = build_engineering_graph(session_factory)
    try:
        result = graph.invoke(
            Command(resume=resume_payload),
            config={"configurable": {"thread_id": thread_id}},
        )
        return {"workflow_id": workflow_id, "stage": result.get("current_stage"), "interrupted": "__interrupt__" in result}
    except Exception as exc:
        _mark_runner_failure(session_factory, workflow_id, str(exc))
        raise


def _mark_runner_failure(session_factory: sessionmaker[Session], workflow_id: str, error: str) -> None:
    with session_factory() as db:
        wf = db.query(Workflow).filter(Workflow.id == workflow_id).first()
        if wf and wf.status not in (WorkflowStatus.COMPLETED, WorkflowStatus.WAITING_APPROVAL):
            wf.status = WorkflowStatus.FAILED
            wf.current_stage = WorkflowStage.FAILED
            wf.error_message = error
            wf.completed_at = datetime.now(timezone.utc)
            project = db.query(Project).filter(Project.id == wf.project_id).first()
            if project:
                project.status = ProjectStatus.FAILED
            db.commit()
            event_bus.publish(workflow_id, "workflow_failed", {"reason": error})
