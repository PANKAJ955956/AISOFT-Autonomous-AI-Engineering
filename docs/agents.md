# Agent Responsibilities & Tool Permissions

Every specialist agent inherits from `BaseSpecialistAgent` (`backend/app/agents/base.py`), exposing:
- Explicit role & versioned system prompt (`backend/app/agents/prompts.py`)
- Typed Pydantic input/output schemas
- Least-privilege tool allowlist enforced by `ToolRegistry`
- Token usage, latency, and cost tracking via `LLMRouter`
- Structured execution logging (`AgentExecution` DB rows)

| Agent | Primary Responsibility | Allowed Tools | Output Artifact(s) |
| :--- | :--- | :--- | :--- |
| **Manager** (`manager`) | Orchestrates plan, dependency graph, retries, quality gates, HITL escalations | `filesystem:read`, `documentation:read` | Execution plan, gate decisions |
| **Product Manager** (`product`) | Analyzes requirements, flags ambiguities, writes user stories & acceptance criteria | `documentation:write` | `PRD.md`, clarification questions |
| **Software Architect** (`architect`) | Selects stack, designs component boundaries, API contracts, risk register | `documentation:write`, `filesystem:read` | `ARCHITECTURE.md`, `openapi_contract.json` |
| **Database Engineer** (`database`) | Designs normalized schema, indexes, SQLAlchemy models, Alembic migrations | `filesystem:write`, `filesystem:read` | `models.py`, `0001_initial.py` |
| **Backend Developer** (`backend`) | Implements FastAPI endpoints, business services, auth, input validation | `filesystem:write`, `filesystem:read` | `main.py`, `routes.py`, `services.py` |
| **Frontend Developer** (`frontend`) | Builds Next.js/React/Tailwind components, auth flows, API clients | `filesystem:write`, `filesystem:read` | `page.tsx`, `api.ts`, `components/` |
| **QA Engineer** (`qa`) | Generates unit/integration tests, runs sandbox test suite, drives self-repair | `filesystem:write`, `sandbox:exec`, `testing:run` | `test_api.py`, `TestResult` records |
| **Security Engineer** (`security`) | Runs static security checks (auth, secrets, SQLi, XSS, prompt/CORS risks) | `filesystem:read`, `testing:scan` | `SECURITY_REPORT.md`, `SecurityFinding` |
| **DevOps Engineer** (`devops`) | Generates Dockerfiles, docker-compose, `.env.example`, GitHub Actions CI | `filesystem:write`, `filesystem:read` | `Dockerfile`, `docker-compose.yml`, `ci.yml` |
| **Code Reviewer** (`reviewer`) | Checks architecture conformance, duplication, maintainability, approves/rejects | `filesystem:read`, `documentation:write` | `CODE_REVIEW.md`, approval verdict |
