"""Explicit LangGraph StateGraph assembly with persistent DB checkpointing."""

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session, sessionmaker

from app.orchestration.checkpoints import DatabaseCheckpointSaver
from app.orchestration.nodes import WorkflowNodeExecutor
from app.orchestration.routing import (
    route_after_clarification,
    route_after_escalation,
    route_after_human_approval,
    route_after_quality_gate,
    route_after_requirements,
    route_after_sandbox_tests,
)
from app.orchestration.state import EngineeringWorkflowState


def build_engineering_graph(session_factory: sessionmaker[Session]):
    """Compile the multi-agent LangGraph StateGraph with SQL-backed checkpointing."""
    nodes = WorkflowNodeExecutor(session_factory)
    checkpointer = DatabaseCheckpointSaver(session_factory)

    builder = StateGraph(EngineeringWorkflowState)
    builder.add_node("requirements_analysis", nodes.requirements_analysis)
    builder.add_node("clarification_gate", nodes.clarification_gate)
    builder.add_node("architecture_design", nodes.architecture_design)
    builder.add_node("task_planning", nodes.task_planning)
    builder.add_node("specialist_execution", nodes.specialist_execution)
    builder.add_node("sandbox_testing", nodes.sandbox_testing)
    builder.add_node("debug_and_repair", nodes.debug_and_repair)
    builder.add_node("escalation_gate", nodes.escalation_gate)
    builder.add_node("security_and_review", nodes.security_and_review)
    builder.add_node("quality_gate", nodes.quality_gate)
    builder.add_node("human_approval", nodes.human_approval)
    builder.add_node("github_publish", nodes.github_publish)
    builder.add_node("failed", nodes.mark_failed)

    builder.add_edge(START, "requirements_analysis")
    builder.add_conditional_edges(
        "requirements_analysis",
        route_after_requirements,
        {
            "clarification_gate": "clarification_gate",
            "architecture_design": "architecture_design",
        },
    )
    builder.add_conditional_edges(
        "clarification_gate",
        route_after_clarification,
        {"architecture_design": "architecture_design", "failed": "failed"},
    )
    builder.add_edge("architecture_design", "task_planning")
    builder.add_edge("task_planning", "specialist_execution")
    builder.add_edge("specialist_execution", "sandbox_testing")
    builder.add_conditional_edges(
        "sandbox_testing",
        route_after_sandbox_tests,
        {
            "security_and_review": "security_and_review",
            "debug_and_repair": "debug_and_repair",
            "escalation_gate": "escalation_gate",
        },
    )
    builder.add_edge("debug_and_repair", "sandbox_testing")
    builder.add_conditional_edges(
        "escalation_gate",
        route_after_escalation,
        {
            "security_and_review": "security_and_review",
            "debug_and_repair": "debug_and_repair",
            "failed": "failed",
        },
    )
    builder.add_edge("security_and_review", "quality_gate")
    builder.add_conditional_edges(
        "quality_gate",
        route_after_quality_gate,
        {"human_approval": "human_approval", "debug_and_repair": "debug_and_repair"},
    )
    builder.add_conditional_edges(
        "human_approval",
        route_after_human_approval,
        {
            "github_publish": "github_publish",
            "debug_and_repair": "debug_and_repair",
            "failed": "failed",
        },
    )
    builder.add_edge("github_publish", END)
    builder.add_edge("failed", END)

    return builder.compile(checkpointer=checkpointer)
