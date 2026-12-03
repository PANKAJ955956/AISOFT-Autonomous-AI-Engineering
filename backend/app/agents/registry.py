"""All 10 specialist agents and centralized registry."""

import re

from app.agents.base import AgentRunContext, AgentRunResult, BaseSpecialistAgent
from app.agents.schemas import (
    ArchitectOutput,
    CodeGenerationOutput,
    CodeReviewOutput,
    ManagerPlanOutput,
    ProductOutput,
    SecurityAuditOutput,
    SecurityFindingSpec,
)
from app.integrations.llm.router import LLMRouter
from app.models.enums import AgentRole


class ManagerAgent(BaseSpecialistAgent[ManagerPlanOutput]):
    role = AgentRole.MANAGER
    display_name = "Manager Agent"
    description = "Orchestrates task decomposition, dependencies, quality gates, and escalations."
    allowed_tools = ["filesystem:read", "documentation:read"]
    output_schema = ManagerPlanOutput


class ProductManagerAgent(BaseSpecialistAgent[ProductOutput]):
    role = AgentRole.PRODUCT
    display_name = "Product Manager Agent"
    description = "Produces PRD, user stories, acceptance criteria, and clarification questions."
    allowed_tools = ["documentation:write"]
    output_schema = ProductOutput


class SoftwareArchitectAgent(BaseSpecialistAgent[ArchitectOutput]):
    role = AgentRole.ARCHITECT
    display_name = "Software Architect Agent"
    description = "Designs system topology, API contracts, service boundaries, and risk controls."
    allowed_tools = ["documentation:write", "filesystem:read"]
    output_schema = ArchitectOutput


class DatabaseEngineerAgent(BaseSpecialistAgent[CodeGenerationOutput]):
    role = AgentRole.DATABASE
    display_name = "Database Engineer Agent"
    description = "Designs relational schemas, indexes, SQLAlchemy models, and migrations."
    allowed_tools = ["filesystem:write", "filesystem:read"]
    output_schema = CodeGenerationOutput


class BackendDeveloperAgent(BaseSpecialistAgent[CodeGenerationOutput]):
    role = AgentRole.BACKEND
    display_name = "Backend Developer Agent"
    description = "Builds FastAPI services, REST endpoints, validation, and business logic."
    allowed_tools = ["filesystem:write", "filesystem:read"]
    output_schema = CodeGenerationOutput


class FrontendDeveloperAgent(BaseSpecialistAgent[CodeGenerationOutput]):
    role = AgentRole.FRONTEND
    display_name = "Frontend Developer Agent"
    description = "Builds responsive Next.js/React/TypeScript UI components and API clients."
    allowed_tools = ["filesystem:write", "filesystem:read"]
    output_schema = CodeGenerationOutput


class QAEngineerAgent(BaseSpecialistAgent[CodeGenerationOutput]):
    role = AgentRole.QA
    display_name = "QA Engineer Agent"
    description = "Authors unit and integration tests and coordinates sandbox verification."
    allowed_tools = ["filesystem:write", "sandbox:exec", "testing:run"]
    output_schema = CodeGenerationOutput


class DevOpsEngineerAgent(BaseSpecialistAgent[CodeGenerationOutput]):
    role = AgentRole.DEVOPS
    display_name = "DevOps Engineer Agent"
    description = "Generates Dockerfiles, compose configurations, and CI/CD pipelines."
    allowed_tools = ["filesystem:write", "filesystem:read"]
    output_schema = CodeGenerationOutput


class SecurityEngineerAgent(BaseSpecialistAgent[SecurityAuditOutput]):
    role = AgentRole.SECURITY
    display_name = "Security Engineer Agent"
    description = "Performs static security scans for secrets, injection, and unsafe primitives."
    allowed_tools = ["filesystem:read", "testing:scan"]
    output_schema = SecurityAuditOutput

    _STATIC_RULES: list[tuple[re.Pattern[str], str, str, str, str]] = [
        (
            re.compile(r"\beval\s*\(|\bexec\s*\("),
            "Dynamic Code Execution Primitive",
            "high",
            "code_execution",
            "Avoid eval()/exec() on untrusted input; use safe parsers.",
        ),
        (
            re.compile(r"shell\s*=\s*True"),
            "Subprocess Shell Execution Enabled",
            "high",
            "command_injection",
            "Pass argument arrays with shell=False to prevent command injection.",
        ),
        (
            re.compile(r"(sk-[A-Za-z0-9\-_]{16,}|ghp_[A-Za-z0-9]{20,})"),
            "Hardcoded Secret Detected",
            "critical",
            "secret_exposure",
            "Remove hardcoded credentials and inject via environment variables.",
        ),
        (
            re.compile(r"allow_origins\s*=\s*\[\s*['\"]\*['\"]\s*\]"),
            "Wildcard CORS Origin",
            "medium",
            "cors_misconfiguration",
            "Restrict CORS allowed_origins to explicit trusted frontend origins.",
        ),
    ]

    def run(self, ctx: AgentRunContext) -> AgentRunResult[SecurityAuditOutput]:
        result = super().run(ctx)
        static_findings: list[SecurityFindingSpec] = []
        for path, content in ctx.existing_files.items():
            for idx, line in enumerate(content.splitlines(), start=1):
                for pattern, title, severity, category, remediation in self._STATIC_RULES:
                    if pattern.search(line):
                        static_findings.append(
                            SecurityFindingSpec(
                                title=title,
                                severity=severity,
                                category=category,
                                file_path=path,
                                line_number=idx,
                                description=f"Static analyzer flagged pattern in `{path}` line {idx}.",
                                remediation=remediation,
                            )
                        )
        if static_findings:
            result.output.findings.extend(static_findings)
            result.output.summary = (
                f"Security scan detected {len(result.output.findings)} finding(s) requiring review."
            )
        return result


class CodeReviewerAgent(BaseSpecialistAgent[CodeReviewOutput]):
    role = AgentRole.REVIEWER
    display_name = "Code Reviewer Agent"
    description = "Reviews architecture alignment, duplication, typing, and maintainability."
    allowed_tools = ["filesystem:read", "documentation:write"]
    output_schema = CodeReviewOutput


AGENT_CLASSES: dict[AgentRole, type[BaseSpecialistAgent]] = {
    AgentRole.MANAGER: ManagerAgent,
    AgentRole.PRODUCT: ProductManagerAgent,
    AgentRole.ARCHITECT: SoftwareArchitectAgent,
    AgentRole.DATABASE: DatabaseEngineerAgent,
    AgentRole.BACKEND: BackendDeveloperAgent,
    AgentRole.FRONTEND: FrontendDeveloperAgent,
    AgentRole.QA: QAEngineerAgent,
    AgentRole.SECURITY: SecurityEngineerAgent,
    AgentRole.DEVOPS: DevOpsEngineerAgent,
    AgentRole.REVIEWER: CodeReviewerAgent,
}


def build_agent(role: AgentRole, router: LLMRouter) -> BaseSpecialistAgent:
    """Instantiate a specialist agent by role."""
    return AGENT_CLASSES[role](router=router)
