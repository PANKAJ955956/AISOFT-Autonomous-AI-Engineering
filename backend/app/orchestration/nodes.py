"""LangGraph node implementations orchestrating specialist agents, DB persistence, and tools."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

from langgraph.types import interrupt
from sqlalchemy.orm import Session, sessionmaker

from app.agents.base import AgentRunContext
from app.agents.registry import build_agent
from app.config import get_settings
from app.integrations.llm.router import LLMRouter
from app.models.agent import AgentExecution
from app.models.artifact import Artifact
from app.models.enums import (
    AgentExecutionStatus,
    AgentRole,
    ApprovalType,
    ArtifactType,
    ProjectStatus,
    SeverityLevel,
    TaskPriority,
    TaskStatus,
    WorkflowStage,
    WorkflowStatus,
)
from app.models.github import GitHubRepository, PullRequest
from app.models.observability import PlatformSetting
from app.models.project import Project
from app.models.quality import SecurityFinding, TestResult
from app.models.task import Task, TaskDependency
from app.models.workflow import Workflow
from app.observability.events import event_bus
from app.observability.metrics import ObservabilityService
from app.orchestration.interrupts import create_pending_approval
from app.orchestration.state import EngineeringWorkflowState
from app.security.encryption import SecretCipher
from app.tools.documentation import build_pull_request_body
from app.tools.filesystem import compute_checksum, sanitize_relative_path
from app.tools.github import get_github_adapter
from app.tools.sandbox import get_sandbox_adapter
from app.tools.testing import run_sandbox_tests


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WorkflowNodeExecutor:
    """Executes LangGraph workflow nodes with full DB persistence and live SSE events."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def _build_runtime_router(self, db: Session, organization_id: str) -> tuple[LLMRouter, dict[str, Any]]:
        settings = get_settings()
        cipher = SecretCipher()
        org_setting = (
            db.query(PlatformSetting)
            .filter(PlatformSetting.organization_id == organization_id)
            .first()
        )
        llm_mode = org_setting.llm_mode if org_setting else settings.llm_mode
        provider = org_setting.default_provider if org_setting else settings.default_llm_provider
        model = org_setting.default_model if org_setting else settings.default_llm_model
        openai_key = (
            cipher.decrypt(org_setting.encrypted_openai_key) if org_setting else None
        ) or settings.openai_api_key
        anthropic_key = (
            cipher.decrypt(org_setting.encrypted_anthropic_key) if org_setting else None
        ) or settings.anthropic_api_key
        gemini_key = (
            cipher.decrypt(org_setting.encrypted_gemini_key) if org_setting else None
        ) or settings.gemini_api_key
        sandbox_mode = org_setting.sandbox_mode if org_setting else settings.sandbox_mode
        e2b_key = (
            cipher.decrypt(org_setting.encrypted_e2b_key) if org_setting else None
        ) or settings.e2b_api_key
        github_mode = org_setting.github_mode if org_setting else settings.github_mode

        router = LLMRouter(
            llm_mode=llm_mode,
            provider=provider,
            model_name=model,
            openai_api_key=openai_key,
            anthropic_api_key=anthropic_key,
            gemini_api_key=gemini_key,
        )
        infra = {
            "sandbox_mode": sandbox_mode,
            "e2b_key": e2b_key,
            "github_mode": github_mode,
            "github_token": settings.github_token,
            "github_base_url": settings.github_api_base_url,
            "sandbox_timeout": settings.sandbox_timeout_seconds,
        }
        return router, infra

    def _update_workflow_stage(
        self,
        db: Session,
        workflow_id: str,
        stage: WorkflowStage,
        status: WorkflowStatus = WorkflowStatus.RUNNING,
        summary_patch: dict[str, Any] | None = None,
    ) -> Workflow:
        workflow = db.query(Workflow).filter(Workflow.id == workflow_id).first()
        if not workflow:
            raise ValueError(f"Workflow not found: {workflow_id}")
        workflow.current_stage = stage
        workflow.status = status
        if not workflow.started_at:
            workflow.started_at = _utcnow()
        if summary_patch:
            merged = dict(workflow.state_summary_json or {})
            merged.update(summary_patch)
            workflow.state_summary_json = merged
        db.flush()
        event_bus.publish(
            workflow_id,
            "stage_changed",
            {"stage": stage.value, "status": status.value, "retry_count": workflow.retry_count},
        )
        return workflow

    def _run_agent_and_record(
        self,
        db: Session,
        *,
        workflow: Workflow,
        stage: WorkflowStage,
        role: AgentRole,
        ctx: AgentRunContext,
        task_id: str | None = None,
        input_summary: str = "",
    ):
        router, _ = self._build_runtime_router(db, workflow.organization_id)
        agent = build_agent(role, router)
        started_at = _utcnow()
        exec_row = AgentExecution(
            organization_id=workflow.organization_id,
            workflow_id=workflow.id,
            task_id=task_id,
            agent_role=role,
            stage=stage.value,
            status=AgentExecutionStatus.RUNNING,
            input_summary=input_summary[:500],
            started_at=started_at,
        )
        db.add(exec_row)
        db.commit()
        db.refresh(exec_row)

        event_bus.publish(
            workflow.id,
            "agent_started",
            {"agent_role": role.value, "stage": stage.value, "execution_id": exec_row.id},
        )

        try:
            result = agent.run(ctx)
            llm = result.llm_result
            exec_row.status = AgentExecutionStatus.COMPLETED
            exec_row.output_summary = getattr(result.output, "summary", "Completed")
            exec_row.prompt_tokens = llm.prompt_tokens
            exec_row.completion_tokens = llm.completion_tokens
            exec_row.cost_usd = llm.cost_usd
            exec_row.duration_ms = llm.latency_ms
            exec_row.completed_at = _utcnow()

            workflow.total_tokens += llm.prompt_tokens + llm.completion_tokens
            workflow.total_cost_usd = round(workflow.total_cost_usd + llm.cost_usd, 6)

            ObservabilityService.record_model_usage(
                db,
                organization_id=workflow.organization_id,
                workflow_id=workflow.id,
                agent_execution_id=exec_row.id,
                provider=llm.provider,
                model_name=llm.model_name,
                prompt_tokens=llm.prompt_tokens,
                completion_tokens=llm.completion_tokens,
                estimated_cost_usd=llm.cost_usd,
                latency_ms=llm.latency_ms,
                is_mock=llm.is_mock,
            )
            db.commit()
            event_bus.publish(
                workflow.id,
                "agent_completed",
                {
                    "agent_role": role.value,
                    "stage": stage.value,
                    "execution_id": exec_row.id,
                    "summary": exec_row.output_summary,
                    "cost_usd": llm.cost_usd,
                },
            )
            return result
        except Exception as exc:
            exec_row.status = AgentExecutionStatus.FAILED
            exec_row.error_message = str(exc)
            exec_row.completed_at = _utcnow()
            db.commit()
            event_bus.publish(
                workflow.id,
                "agent_failed",
                {"agent_role": role.value, "stage": stage.value, "error": str(exc)},
            )
            raise

    def _upsert_artifacts(
        self,
        db: Session,
        *,
        workflow: Workflow,
        agent_role: AgentRole,
        task_id: str | None,
        files_spec: list[dict[str, str]],
        state_files: dict[str, str],
    ) -> dict[str, str]:
        updated = dict(state_files)
        for item in files_spec:
            safe_path = sanitize_relative_path(item["file_path"])
            content = item["content"]
            checksum = compute_checksum(content)
            existing = (
                db.query(Artifact)
                .filter(Artifact.project_id == workflow.project_id, Artifact.file_path == safe_path)
                .order_by(Artifact.version.desc())
                .first()
            )
            version = (existing.version + 1) if existing else 1
            art_type_raw = item.get("artifact_type", "backend_code")
            try:
                art_type = ArtifactType(art_type_raw)
            except ValueError:
                art_type = ArtifactType.BACKEND_CODE
            db.add(
                Artifact(
                    organization_id=workflow.organization_id,
                    project_id=workflow.project_id,
                    workflow_id=workflow.id,
                    task_id=task_id,
                    created_by_agent=agent_role,
                    file_path=safe_path,
                    artifact_type=art_type,
                    language=item.get("language", "text"),
                    content=content,
                    version=version,
                    checksum=checksum,
                )
            )
            updated[safe_path] = content
        db.commit()
        return updated

    def requirements_analysis(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            wf = self._update_workflow_stage(
                db, state["workflow_id"], WorkflowStage.REQUIREMENTS_ANALYSIS
            )
            project = db.query(Project).filter(Project.id == wf.project_id).first()
            if project:
                project.status = ProjectStatus.PLANNING
                db.commit()

            ctx = AgentRunContext(
                project_name=state["project_name"],
                requirements_text=state["requirements_text"],
                clarification_answers=state.get("clarification_answers", {}),
                current_cost_usd=wf.total_cost_usd,
                budget_limit_usd=wf.budget_limit_usd,
            )
            res = self._run_agent_and_record(
                db,
                workflow=wf,
                stage=WorkflowStage.REQUIREMENTS_ANALYSIS,
                role=AgentRole.PRODUCT,
                ctx=ctx,
                input_summary=state["requirements_text"][:300],
            )
            out = res.output
            if project:
                project.prd_markdown = out.prd_markdown
                db.commit()
            files = self._upsert_artifacts(
                db,
                workflow=wf,
                agent_role=AgentRole.PRODUCT,
                task_id=None,
                files_spec=[
                    {
                        "file_path": "docs/PRD.md",
                        "language": "markdown",
                        "artifact_type": "document",
                        "content": out.prd_markdown,
                    }
                ],
                state_files=state.get("files", {}),
            )
            return {
                "current_stage": WorkflowStage.REQUIREMENTS_ANALYSIS.value,
                "needs_clarification": out.needs_clarification,
                "clarification_questions": out.clarification_questions,
                "prd_markdown": out.prd_markdown,
                "files": files,
                "total_cost_usd": wf.total_cost_usd,
                "total_tokens": wf.total_tokens,
            }

    def clarification_gate(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            wf = db.query(Workflow).filter(Workflow.id == state["workflow_id"]).first()
            create_pending_approval(
                db,
                workflow=wf,
                approval_type=ApprovalType.REQUIREMENT_CLARIFICATION,
                stage=WorkflowStage.CLARIFICATION_GATE.value,
                title="Clarify Requirements Before Architecture Design",
                description="Product Manager identified missing requirements details.",
                payload={"questions": state.get("clarification_questions", [])},
                requested_by_agent="product",
            )

        decision_payload = interrupt(
            {
                "approval_type": ApprovalType.REQUIREMENT_CLARIFICATION.value,
                "questions": state.get("clarification_questions", []),
            }
        )
        answers = decision_payload.get("clarification_answers", {}) if isinstance(decision_payload, dict) else {}
        decision = decision_payload.get("decision", "approved") if isinstance(decision_payload, dict) else "approved"

        with self._session_factory() as db:
            wf = self._update_workflow_stage(
                db, state["workflow_id"], WorkflowStage.CLARIFICATION_GATE, WorkflowStatus.RUNNING
            )
            project = db.query(Project).filter(Project.id == wf.project_id).first()
            if project and answers:
                merged_ans = dict(project.clarification_answers or {})
                merged_ans.update(answers)
                project.clarification_answers = merged_ans
                db.commit()

        return {
            "clarification_answers": {**state.get("clarification_answers", {}), **answers},
            "clarification_approved": decision != "rejected",
            "current_stage": WorkflowStage.CLARIFICATION_GATE.value,
        }

    def architecture_design(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            wf = self._update_workflow_stage(
                db, state["workflow_id"], WorkflowStage.ARCHITECTURE_DESIGN
            )
            ctx = AgentRunContext(
                project_name=state["project_name"],
                requirements_text=state["requirements_text"],
                clarification_answers=state.get("clarification_answers", {}),
                prd_markdown=state.get("prd_markdown", ""),
                current_cost_usd=wf.total_cost_usd,
                budget_limit_usd=wf.budget_limit_usd,
            )
            res = self._run_agent_and_record(
                db,
                workflow=wf,
                stage=WorkflowStage.ARCHITECTURE_DESIGN,
                role=AgentRole.ARCHITECT,
                ctx=ctx,
                input_summary="Design system architecture and API contracts",
            )
            out = res.output
            project = db.query(Project).filter(Project.id == wf.project_id).first()
            if project:
                project.architecture_markdown = out.architecture_markdown
                project.tech_spec_markdown = str(out.api_contracts)
                project.status = ProjectStatus.IN_PROGRESS
                db.commit()

            files = self._upsert_artifacts(
                db,
                workflow=wf,
                agent_role=AgentRole.ARCHITECT,
                task_id=None,
                files_spec=[
                    {
                        "file_path": "docs/ARCHITECTURE.md",
                        "language": "markdown",
                        "artifact_type": "architecture",
                        "content": out.architecture_markdown,
                    }
                ],
                state_files=state.get("files", {}),
            )
            return {
                "current_stage": WorkflowStage.ARCHITECTURE_DESIGN.value,
                "architecture_markdown": out.architecture_markdown,
                "files": files,
                "total_cost_usd": wf.total_cost_usd,
                "total_tokens": wf.total_tokens,
            }

    def task_planning(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            wf = self._update_workflow_stage(db, state["workflow_id"], WorkflowStage.TASK_PLANNING)
            ctx = AgentRunContext(
                project_name=state["project_name"],
                requirements_text=state["requirements_text"],
                prd_markdown=state.get("prd_markdown", ""),
                architecture_markdown=state.get("architecture_markdown", ""),
                current_cost_usd=wf.total_cost_usd,
                budget_limit_usd=wf.budget_limit_usd,
            )
            res = self._run_agent_and_record(
                db,
                workflow=wf,
                stage=WorkflowStage.TASK_PLANNING,
                role=AgentRole.MANAGER,
                ctx=ctx,
                input_summary="Decompose architecture into dependency-ordered tasks",
            )
            key_to_task_id: dict[str, str] = {}
            planned_dicts: list[dict[str, Any]] = []
            for spec in res.output.tasks:
                prio = TaskPriority(spec.priority) if spec.priority in {p.value for p in TaskPriority} else TaskPriority.MEDIUM
                row = Task(
                    organization_id=wf.organization_id,
                    project_id=wf.project_id,
                    workflow_id=wf.id,
                    title=spec.title,
                    description=spec.description,
                    assigned_agent=spec.assigned_agent,
                    status=TaskStatus.PENDING,
                    priority=prio,
                    acceptance_criteria=spec.acceptance_criteria,
                )
                db.add(row)
                db.flush()
                key_to_task_id[spec.key] = row.id
                planned_dicts.append({**spec.model_dump(), "task_id": row.id, "assigned_agent": spec.assigned_agent.value})

            for spec in res.output.tasks:
                t_id = key_to_task_id[spec.key]
                for dep_key in spec.depends_on:
                    dep_id = key_to_task_id.get(dep_key)
                    if dep_id:
                        db.add(TaskDependency(task_id=t_id, depends_on_task_id=dep_id))
            db.commit()
            return {
                "current_stage": WorkflowStage.TASK_PLANNING.value,
                "tasks_plan": planned_dicts,
                "total_cost_usd": wf.total_cost_usd,
                "total_tokens": wf.total_tokens,
            }

    def specialist_execution(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        """Execute planned tasks in topological waves, running independent agents in parallel."""
        tasks = list(state.get("tasks_plan", []))
        completed_keys: set[str] = set()
        files = dict(state.get("files", {}))

        with self._session_factory() as db:
            wf = self._update_workflow_stage(
                db, state["workflow_id"], WorkflowStage.SPECIALIST_EXECUTION
            )

        while len(completed_keys) < len(tasks):
            ready = [
                t for t in tasks
                if t["key"] not in completed_keys
                and all(dep in completed_keys for dep in t.get("depends_on", []))
            ]
            if not ready:
                raise RuntimeError("Cyclic or unsatisfiable task dependency detected.")

            def _run_task(task_item: dict[str, Any]):
                role = AgentRole(task_item["assigned_agent"])
                with self._session_factory() as task_db:
                    local_wf = task_db.query(Workflow).filter(Workflow.id == state["workflow_id"]).first()
                    task_row = task_db.query(Task).filter(Task.id == task_item["task_id"]).first()
                    if task_row:
                        task_row.status = TaskStatus.IN_PROGRESS
                        task_db.commit()
                    ctx = AgentRunContext(
                        project_name=state["project_name"],
                        requirements_text=state["requirements_text"],
                        clarification_answers=state.get("clarification_answers", {}),
                        prd_markdown=state.get("prd_markdown", ""),
                        architecture_markdown=state.get("architecture_markdown", ""),
                        existing_files=files,
                        retry_count=int(state.get("retry_count", 0)),
                        current_cost_usd=local_wf.total_cost_usd,
                        budget_limit_usd=local_wf.budget_limit_usd,
                        simulate_bug_once=bool(state.get("simulate_bug_once", False)),
                    )
                    res = self._run_agent_and_record(
                        task_db,
                        workflow=local_wf,
                        stage=WorkflowStage.SPECIALIST_EXECUTION,
                        role=role,
                        ctx=ctx,
                        task_id=task_item["task_id"],
                        input_summary=task_item["title"],
                    )
                    if task_row:
                        task_row.status = TaskStatus.COMPLETED
                        task_row.output_summary = res.output.summary
                        task_db.commit()
                    return task_item["key"], role, task_item["task_id"], res.output.files

            with ThreadPoolExecutor(max_workers=min(4, len(ready))) as pool:
                wave_results = list(pool.map(_run_task, ready))

            with self._session_factory() as db:
                wf = db.query(Workflow).filter(Workflow.id == state["workflow_id"]).first()
                for key, role, task_id, gen_files in wave_results:
                    files = self._upsert_artifacts(
                        db,
                        workflow=wf,
                        agent_role=role,
                        task_id=task_id,
                        files_spec=[f.model_dump() for f in gen_files],
                        state_files=files,
                    )
                    completed_keys.add(key)

        with self._session_factory() as db:
            wf = db.query(Workflow).filter(Workflow.id == state["workflow_id"]).first()
            return {
                "current_stage": WorkflowStage.SPECIALIST_EXECUTION.value,
                "files": files,
                "total_cost_usd": wf.total_cost_usd,
                "total_tokens": wf.total_tokens,
            }

    def sandbox_testing(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            wf = self._update_workflow_stage(db, state["workflow_id"], WorkflowStage.SANDBOX_TESTING)
            ctx = AgentRunContext(
                project_name=state["project_name"],
                requirements_text=state["requirements_text"],
                existing_files=state.get("files", {}),
                retry_count=int(state.get("retry_count", 0)),
                current_cost_usd=wf.total_cost_usd,
                budget_limit_usd=wf.budget_limit_usd,
            )
            qa_res = self._run_agent_and_record(
                db,
                workflow=wf,
                stage=WorkflowStage.SANDBOX_TESTING,
                role=AgentRole.QA,
                ctx=ctx,
                input_summary="Generate automated tests and execute in isolated sandbox",
            )
            files = self._upsert_artifacts(
                db,
                workflow=wf,
                agent_role=AgentRole.QA,
                task_id=None,
                files_spec=[f.model_dump() for f in qa_res.output.files],
                state_files=state.get("files", {}),
            )
            _, infra = self._build_runtime_router(db, wf.organization_id)
            adapter = get_sandbox_adapter(
                sandbox_mode=infra["sandbox_mode"],
                e2b_api_key=infra["e2b_key"],
            )
            report = run_sandbox_tests(
                adapter=adapter,
                files=files,
                timeout_seconds=infra["sandbox_timeout"],
            )
            test_row = TestResult(
                organization_id=wf.organization_id,
                project_id=wf.project_id,
                workflow_id=wf.id,
                suite_name=report.suite_name,
                framework=report.framework,
                passed=report.passed,
                total_tests=report.total_tests,
                passed_tests=report.passed_tests,
                failed_tests=report.failed_tests,
                skipped_tests=report.skipped_tests,
                duration_ms=report.duration_ms,
                stdout=report.stdout,
                stderr=report.stderr,
                is_simulated=report.is_simulated,
                sandbox_provider=report.sandbox_provider,
                details_json={"command_audit": report.command_audit},
            )
            db.add(test_row)
            db.commit()

            event_bus.publish(
                wf.id,
                "tests_completed",
                {
                    "passed": report.passed,
                    "passed_tests": report.passed_tests,
                    "failed_tests": report.failed_tests,
                    "is_simulated": report.is_simulated,
                    "sandbox_provider": report.sandbox_provider,
                },
            )
            return {
                "current_stage": WorkflowStage.SANDBOX_TESTING.value,
                "files": files,
                "test_passed": report.passed,
                "test_failure_logs": report.stderr,
                "test_report": {
                    "passed": report.passed,
                    "total_tests": report.total_tests,
                    "passed_tests": report.passed_tests,
                    "failed_tests": report.failed_tests,
                    "is_simulated": report.is_simulated,
                    "sandbox_provider": report.sandbox_provider,
                    "stdout": report.stdout,
                    "stderr": report.stderr,
                },
            }

    def debug_and_repair(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        next_retry = int(state.get("retry_count", 0)) + 1
        with self._session_factory() as db:
            wf = self._update_workflow_stage(db, state["workflow_id"], WorkflowStage.DEBUG_AND_REPAIR)
            wf.retry_count = next_retry
            db.commit()

            ctx = AgentRunContext(
                project_name=state["project_name"],
                requirements_text=state["requirements_text"],
                existing_files=state.get("files", {}),
                test_failure_logs=state.get("test_failure_logs", "Human requested repair."),
                retry_count=next_retry,
                current_cost_usd=wf.total_cost_usd,
                budget_limit_usd=wf.budget_limit_usd,
                simulate_bug_once=bool(state.get("simulate_bug_once", False)),
            )
            repair_res = self._run_agent_and_record(
                db,
                workflow=wf,
                stage=WorkflowStage.DEBUG_AND_REPAIR,
                role=AgentRole.BACKEND,
                ctx=ctx,
                input_summary=f"Repair iteration #{next_retry}",
            )
            files = self._upsert_artifacts(
                db,
                workflow=wf,
                agent_role=AgentRole.BACKEND,
                task_id=None,
                files_spec=[f.model_dump() for f in repair_res.output.files],
                state_files=state.get("files", {}),
            )
            return {
                "current_stage": WorkflowStage.DEBUG_AND_REPAIR.value,
                "retry_count": next_retry,
                "files": files,
                "total_cost_usd": wf.total_cost_usd,
                "total_tokens": wf.total_tokens,
            }

    def escalation_gate(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            wf = db.query(Workflow).filter(Workflow.id == state["workflow_id"]).first()
            create_pending_approval(
                db,
                workflow=wf,
                approval_type=ApprovalType.ESCALATION_REVIEW,
                stage=WorkflowStage.DEBUG_AND_REPAIR.value,
                title="Retry Limit Reached — Escalation Review Required",
                description="Automated self-repair exhausted retries. Approve to proceed or request changes.",
                payload={
                    "retry_count": state.get("retry_count", 0),
                    "test_failure_logs": state.get("test_failure_logs", ""),
                },
                requested_by_agent="manager",
            )
        decision_payload = interrupt({"approval_type": ApprovalType.ESCALATION_REVIEW.value})
        decision = decision_payload.get("decision", "rejected") if isinstance(decision_payload, dict) else "rejected"
        return {"human_publish_decision": decision}

    def security_and_review(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            wf = self._update_workflow_stage(
                db, state["workflow_id"], WorkflowStage.SECURITY_AND_REVIEW
            )

        def _run_security():
            with self._session_factory() as s_db:
                local_wf = s_db.query(Workflow).filter(Workflow.id == state["workflow_id"]).first()
                ctx = AgentRunContext(
                    project_name=state["project_name"],
                    requirements_text=state["requirements_text"],
                    existing_files=state.get("files", {}),
                    current_cost_usd=local_wf.total_cost_usd,
                    budget_limit_usd=local_wf.budget_limit_usd,
                )
                return self._run_agent_and_record(
                    s_db,
                    workflow=local_wf,
                    stage=WorkflowStage.SECURITY_AND_REVIEW,
                    role=AgentRole.SECURITY,
                    ctx=ctx,
                    input_summary="Static & architectural security review",
                )

        def _run_review():
            with self._session_factory() as r_db:
                local_wf = r_db.query(Workflow).filter(Workflow.id == state["workflow_id"]).first()
                ctx = AgentRunContext(
                    project_name=state["project_name"],
                    requirements_text=state["requirements_text"],
                    architecture_markdown=state.get("architecture_markdown", ""),
                    existing_files=state.get("files", {}),
                    current_cost_usd=local_wf.total_cost_usd,
                    budget_limit_usd=local_wf.budget_limit_usd,
                )
                return self._run_agent_and_record(
                    r_db,
                    workflow=local_wf,
                    stage=WorkflowStage.SECURITY_AND_REVIEW,
                    role=AgentRole.REVIEWER,
                    ctx=ctx,
                    input_summary="Code quality & maintainability review",
                )

        with ThreadPoolExecutor(max_workers=2) as pool:
            sec_future = pool.submit(_run_security)
            rev_future = pool.submit(_run_review)
            sec_res = sec_future.result()
            rev_res = rev_future.result()

        with self._session_factory() as db:
            wf = db.query(Workflow).filter(Workflow.id == state["workflow_id"]).first()
            findings_dicts: list[dict[str, Any]] = []
            for f in sec_res.output.findings:
                sev = SeverityLevel(f.severity) if f.severity in {s.value for s in SeverityLevel} else SeverityLevel.MEDIUM
                db.add(
                    SecurityFinding(
                        organization_id=wf.organization_id,
                        project_id=wf.project_id,
                        workflow_id=wf.id,
                        title=f.title,
                        severity=sev,
                        category=f.category,
                        file_path=f.file_path,
                        line_number=f.line_number,
                        description=f.description,
                        remediation=f.remediation,
                    )
                )
                findings_dicts.append(f.model_dump())

            files = self._upsert_artifacts(
                db,
                workflow=wf,
                agent_role=AgentRole.SECURITY,
                task_id=None,
                files_spec=[
                    {
                        "file_path": "docs/SECURITY_REPORT.md",
                        "language": "markdown",
                        "artifact_type": "security_report",
                        "content": sec_res.output.report_markdown,
                    },
                    {
                        "file_path": "docs/CODE_REVIEW.md",
                        "language": "markdown",
                        "artifact_type": "review_report",
                        "content": rev_res.output.review_markdown,
                    },
                ],
                state_files=state.get("files", {}),
            )
            return {
                "current_stage": WorkflowStage.SECURITY_AND_REVIEW.value,
                "security_findings": findings_dicts,
                "security_report_markdown": sec_res.output.report_markdown,
                "review_approved": rev_res.output.approved,
                "review_comments": rev_res.output.comments,
                "review_markdown": rev_res.output.review_markdown,
                "files": files,
            }

    def quality_gate(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            self._update_workflow_stage(db, state["workflow_id"], WorkflowStage.QUALITY_GATE)
        critical_or_high = [
            f for f in state.get("security_findings", []) if f.get("severity") in ("critical", "high")
        ]
        passed = bool(state.get("test_passed")) and bool(state.get("review_approved")) and not critical_or_high
        reason = "All quality gates passed." if passed else (
            f"Quality gate blocked: test_passed={state.get('test_passed')}, "
            f"review_approved={state.get('review_approved')}, "
            f"high_findings={len(critical_or_high)}"
        )
        return {
            "current_stage": WorkflowStage.QUALITY_GATE.value,
            "quality_passed": passed,
            "quality_reason": reason,
        }

    def human_approval(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            wf = db.query(Workflow).filter(Workflow.id == state["workflow_id"]).first()
            create_pending_approval(
                db,
                workflow=wf,
                approval_type=ApprovalType.GITHUB_PUBLISH,
                stage=WorkflowStage.HUMAN_APPROVAL.value,
                title="Approve GitHub Branch & Pull Request Creation",
                description=(
                    f"Quality gate status: {state.get('quality_reason', 'Ready')}. "
                    "Approve to publish branch and open PR (merge remains human-controlled)."
                ),
                payload={
                    "quality_passed": state.get("quality_passed", False),
                    "test_report": state.get("test_report", {}),
                    "security_findings_count": len(state.get("security_findings", [])),
                    "review_approved": state.get("review_approved", False),
                    "files_count": len(state.get("files", {})),
                },
                requested_by_agent="manager",
            )

        decision_payload = interrupt(
            {
                "approval_type": ApprovalType.GITHUB_PUBLISH.value,
                "quality_passed": state.get("quality_passed", False),
            }
        )
        decision = decision_payload.get("decision", "rejected") if isinstance(decision_payload, dict) else "rejected"
        comment = decision_payload.get("comment", "") if isinstance(decision_payload, dict) else ""

        with self._session_factory() as db:
            self._update_workflow_stage(
                db, state["workflow_id"], WorkflowStage.HUMAN_APPROVAL, WorkflowStatus.RUNNING
            )
            db.commit()

        return {
            "human_publish_decision": decision,
            "human_publish_comment": comment,
            "current_stage": WorkflowStage.HUMAN_APPROVAL.value,
        }

    def github_publish(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            wf = self._update_workflow_stage(db, state["workflow_id"], WorkflowStage.GITHUB_PUBLISH)
            project = db.query(Project).filter(Project.id == wf.project_id).first()
            repo_record = (
                db.query(GitHubRepository)
                .filter(
                    GitHubRepository.organization_id == wf.organization_id,
                    GitHubRepository.project_id == wf.project_id,
                )
                .first()
            )
            owner = repo_record.owner if repo_record else "aisoft-org"
            repo_name = repo_record.repo_name if repo_record else (
                (project.target_repo.split("/")[-1] if project and project.target_repo and "/" in project.target_repo else None)
                or "generated-project"
            )
            base_branch = repo_record.default_branch if repo_record else "main"
            cipher = SecretCipher()
            _, infra = self._build_runtime_router(db, wf.organization_id)
            token = (
                cipher.decrypt(repo_record.encrypted_token) if repo_record and repo_record.encrypted_token else None
            ) or infra["github_token"]

            adapter = get_github_adapter(
                github_mode=infra["github_mode"],
                token=token,
                base_url=infra["github_base_url"],
            )
            test_rep = state.get("test_report", {})
            pr_body = build_pull_request_body(
                project_name=state["project_name"],
                summary=f"Generated by AISOFT Multi-Agent Platform for workflow `{wf.id}`.",
                changed_files=sorted(state.get("files", {}).keys()),
                test_summary=(
                    f"- Passed: `{test_rep.get('passed')}` ({test_rep.get('passed_tests', 0)}/"
                    f"{test_rep.get('total_tests', 0)})\n"
                    f"- Sandbox Provider: `{test_rep.get('sandbox_provider', 'mock')}` "
                    f"(Simulated: `{test_rep.get('is_simulated', True)}`)"
                ),
                security_summary=f"Findings detected: `{len(state.get('security_findings', []))}`",
                review_summary=f"Reviewer approved: `{state.get('review_approved', True)}`",
            )
            branch_name = f"aisoft/feat-{wf.id[:8]}"
            pr_res = adapter.create_branch_commit_and_pr(
                owner=owner,
                repo=repo_name,
                base_branch=base_branch,
                branch_name=branch_name,
                commit_message=f"feat: autonomous implementation for {state['project_name']}",
                files=state.get("files", {}),
                pr_title=f"[AISOFT] {state['project_name']}",
                pr_body=pr_body,
            )
            pr_row = PullRequest(
                organization_id=wf.organization_id,
                project_id=wf.project_id,
                workflow_id=wf.id,
                repository_id=repo_record.id if repo_record else None,
                repo_full_name=pr_res.repo_full_name,
                branch_name=pr_res.branch_name,
                base_branch=pr_res.base_branch,
                commit_sha=pr_res.commit_sha,
                pr_number=pr_res.pr_number,
                pr_url=pr_res.pr_url,
                title=pr_res.title,
                body=pr_res.body,
                status=pr_res.status,
                review_status=pr_res.review_status,
                is_simulated=pr_res.is_simulated,
            )
            db.add(pr_row)
            wf.current_stage = WorkflowStage.COMPLETED
            wf.status = WorkflowStatus.COMPLETED
            wf.completed_at = _utcnow()
            if project:
                project.status = ProjectStatus.COMPLETED
            db.commit()

            event_bus.publish(
                wf.id,
                "workflow_completed",
                {
                    "pr_url": pr_res.pr_url,
                    "branch_name": pr_res.branch_name,
                    "is_simulated": pr_res.is_simulated,
                },
            )
            return {
                "current_stage": WorkflowStage.COMPLETED.value,
                "pull_request": {
                    "pr_url": pr_res.pr_url,
                    "branch_name": pr_res.branch_name,
                    "pr_number": pr_res.pr_number,
                    "is_simulated": pr_res.is_simulated,
                },
            }

    def mark_failed(self, state: EngineeringWorkflowState) -> dict[str, Any]:
        with self._session_factory() as db:
            wf = self._update_workflow_stage(
                db, state["workflow_id"], WorkflowStage.FAILED, WorkflowStatus.FAILED
            )
            reason = state.get("error_message") or state.get("human_publish_comment") or "Workflow rejected or failed."
            wf.error_message = reason
            wf.completed_at = _utcnow()
            project = db.query(Project).filter(Project.id == wf.project_id).first()
            if project:
                project.status = ProjectStatus.FAILED
            db.commit()
            event_bus.publish(wf.id, "workflow_failed", {"reason": reason})
            return {"current_stage": WorkflowStage.FAILED.value, "error_message": reason}
