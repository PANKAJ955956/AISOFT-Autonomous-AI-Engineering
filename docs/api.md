# API Documentation

Base URL: `/api/v1` (OpenAPI interactive docs available at `/docs` and `/openapi.json` when running FastAPI).

## Authentication & RBAC
- `POST /auth/register` — Create organization + admin account; returns JWT bearer token.
- `POST /auth/login` — Authenticate and issue JWT bearer token.
- `GET /auth/me` — Return active authenticated user profile.

## Projects
- `POST /projects` *(admin, engineer)* — Create a new software project.
- `GET /projects` — List organization projects.
- `GET /projects/{project_id}` — Fetch project requirements, PRD, technical spec, architecture.
- `PATCH /projects/{project_id}` *(admin, engineer)* — Update project details or clarification answers.

## Workflows & Checkpoints
- `POST /workflows` *(admin, engineer)* — Launch LangGraph multi-agent workflow (inline or Celery).
- `GET /workflows` — List organization workflows.
- `GET /workflows/{workflow_id}` — Inspect workflow status, stage, retries, tokens, and USD cost.
- `GET /workflows/{workflow_id}/checkpoints` — List persisted SQL checkpoints for resumability.
- `GET /workflows/{workflow_id}/stream` — Server-Sent Events (SSE) stream of live stage & agent events.

## Agents, Tasks, Artifacts & Quality
- `GET /agents` — List all 10 specialist agents, prompt versions, and least-privilege tool allowlists.
- `GET /agents/executions` — List agent execution history, durations, tokens, and cost.
- `GET /tasks` — List planned tasks and dependency edges (`depends_on`).
- `GET /artifacts` — List latest version of each generated file in project workspace.
- `GET /artifacts/quality` — Retrieve automated `test_results` (with `is_simulated` flag) and `security_findings`.

## Approvals & GitHub
- `GET /approvals` — List human-in-the-loop approval checkpoints.
- `POST /approvals/{approval_id}/decide` *(admin, engineer, reviewer)* — Submit `approved`, `rejected`, or `changes_requested` and resume workflow from SQL checkpoint.
- `POST /github/connect` *(admin, engineer)* — Connect repository with encrypted token.
- `GET /github/pull-requests` — List generated pull requests.
- `POST /github/pull-requests/{pr_id}/approve-merge` *(admin, reviewer)* — Explicit human merge readiness approval.

## Settings, Metrics & Health
- `GET /settings` / `PUT /settings` — Manage LLM mode, provider, model, masked API keys, sandbox, GitHub, retries, and budgets.
- `GET /metrics/dashboard` — KPI summary, agent utilization, and recent audit trail.
- `GET /health` — Database health check and active runtime mode disclosure.
