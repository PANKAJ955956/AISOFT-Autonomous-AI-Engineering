"""Typed LangGraph state definition for the autonomous engineering workflow."""

from typing import Any, TypedDict


class EngineeringWorkflowState(TypedDict, total=False):
    workflow_id: str
    organization_id: str
    project_id: str
    project_name: str
    requirements_text: str
    clarification_answers: dict[str, str]
    auto_approve_clarifications: bool
    needs_clarification: bool
    clarification_questions: list[str]
    clarification_approved: bool

    prd_markdown: str
    architecture_markdown: str
    tasks_plan: list[dict[str, Any]]
    files: dict[str, str]

    test_passed: bool
    test_report: dict[str, Any]
    test_failure_logs: str

    security_findings: list[dict[str, Any]]
    security_report_markdown: str
    review_approved: bool
    review_comments: list[str]
    review_markdown: str

    quality_passed: bool
    quality_reason: str

    retry_count: int
    max_retries: int
    total_cost_usd: float
    budget_limit_usd: float
    total_tokens: int

    human_publish_decision: str
    human_publish_comment: str
    pull_request: dict[str, Any]

    current_stage: str
    error_message: str
    simulate_bug_once: bool
