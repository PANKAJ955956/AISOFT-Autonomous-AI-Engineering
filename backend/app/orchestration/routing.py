"""Conditional edge routing functions for the LangGraph state machine."""

from app.orchestration.state import EngineeringWorkflowState


def route_after_requirements(state: EngineeringWorkflowState) -> str:
    if state.get("needs_clarification") and not state.get("auto_approve_clarifications"):
        return "clarification_gate"
    return "architecture_design"


def route_after_clarification(state: EngineeringWorkflowState) -> str:
    if state.get("clarification_approved", True):
        return "architecture_design"
    return "failed"


def route_after_sandbox_tests(state: EngineeringWorkflowState) -> str:
    if state.get("test_passed"):
        return "security_and_review"
    retry_count = int(state.get("retry_count", 0))
    max_retries = int(state.get("max_retries", 3))
    if retry_count < max_retries:
        return "debug_and_repair"
    return "escalation_gate"


def route_after_escalation(state: EngineeringWorkflowState) -> str:
    decision = state.get("human_publish_decision", "rejected")
    if decision == "approved":
        return "security_and_review"
    if decision == "changes_requested":
        return "debug_and_repair"
    return "failed"


def route_after_quality_gate(state: EngineeringWorkflowState) -> str:
    if state.get("quality_passed"):
        return "human_approval"
    retry_count = int(state.get("retry_count", 0))
    max_retries = int(state.get("max_retries", 3))
    if retry_count < max_retries:
        return "debug_and_repair"
    return "human_approval"


def route_after_human_approval(state: EngineeringWorkflowState) -> str:
    decision = state.get("human_publish_decision", "rejected")
    if decision == "approved":
        return "github_publish"
    if decision == "changes_requested":
        return "debug_and_repair"
    return "failed"
