"""Base specialist agent class with tool permissions, logging, and LLM routing."""

from dataclasses import dataclass, field
from typing import Any, Generic, Type, TypeVar

from pydantic import BaseModel

from app.agents.prompts import PROMPT_VERSIONS, SYSTEM_PROMPTS
from app.integrations.llm.base import LLMInvocationResult
from app.integrations.llm.router import LLMRouter
from app.models.enums import AgentRole
from app.security.prompt_guard import wrap_untrusted_block

TOutput = TypeVar("TOutput", bound=BaseModel)


@dataclass
class AgentRunContext:
    project_name: str
    requirements_text: str
    clarification_answers: dict[str, Any] = field(default_factory=dict)
    prd_markdown: str = ""
    architecture_markdown: str = ""
    existing_files: dict[str, str] = field(default_factory=dict)
    test_failure_logs: str = ""
    retry_count: int = 0
    current_cost_usd: float = 0.0
    budget_limit_usd: float = 10.0
    simulate_bug_once: bool = False


@dataclass
class AgentRunResult(Generic[TOutput]):
    role: AgentRole
    output: TOutput
    llm_result: LLMInvocationResult


class BaseSpecialistAgent(Generic[TOutput]):
    """Shared base implementation for all specialist agents."""

    role: AgentRole
    display_name: str
    description: str
    allowed_tools: list[str]
    output_schema: Type[TOutput]

    def __init__(self, router: LLMRouter) -> None:
        self.router = router
        self.system_prompt = SYSTEM_PROMPTS[self.role]
        self.prompt_version = PROMPT_VERSIONS[self.role]

    def build_user_prompt(self, ctx: AgentRunContext) -> str:
        """Construct prompt isolating untrusted requirements inside explicit XML-like delimiters."""
        req_block = wrap_untrusted_block("project_requirements", ctx.requirements_text)
        parts = [f"Project Name: {ctx.project_name}", req_block]
        if ctx.clarification_answers:
            parts.append(f"Clarifications: {ctx.clarification_answers}")
        if ctx.prd_markdown:
            parts.append(f"PRD Summary:\n{ctx.prd_markdown[:2500]}")
        if ctx.architecture_markdown:
            parts.append(f"Architecture:\n{ctx.architecture_markdown[:2500]}")
        if ctx.test_failure_logs:
            parts.append(f"Failure Logs to Repair:\n{ctx.test_failure_logs[:2500]}")
        return "\n\n".join(parts)

    def run(self, ctx: AgentRunContext) -> AgentRunResult[TOutput]:
        user_prompt = self.build_user_prompt(ctx)
        llm_res = self.router.invoke(
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            response_schema=self.output_schema,
            current_cost_usd=ctx.current_cost_usd,
            budget_limit_usd=ctx.budget_limit_usd,
            context={
                "agent_role": self.role.value,
                "project_name": ctx.project_name,
                "requirements_text": ctx.requirements_text,
                "clarification_answers": ctx.clarification_answers,
                "retry_count": ctx.retry_count,
                "simulate_bug_once": ctx.simulate_bug_once,
            },
        )
        parsed = self.output_schema.model_validate(llm_res.structured_output)
        return AgentRunResult(role=self.role, output=parsed, llm_result=llm_res)
