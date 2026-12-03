"""Durable Celery tasks for starting and resuming LangGraph workflows."""

from app.database import SessionLocal
from app.services.workflow_runner import run_workflow_graph, resume_workflow_graph
from app.workers.celery_app import celery_app


@celery_app.task(name="aisoft.run_workflow", bind=True, max_retries=2)
def execute_workflow_task(self, workflow_id: str, auto_approve_clarifications: bool = False) -> dict:
    return run_workflow_graph(
        session_factory=SessionLocal,
        workflow_id=workflow_id,
        auto_approve_clarifications=auto_approve_clarifications,
    )


@celery_app.task(name="aisoft.resume_workflow", bind=True, max_retries=2)
def resume_workflow_task(self, workflow_id: str, resume_payload: dict) -> dict:
    return resume_workflow_graph(
        session_factory=SessionLocal,
        workflow_id=workflow_id,
        resume_payload=resume_payload,
    )
