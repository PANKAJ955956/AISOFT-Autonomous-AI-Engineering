# AISOFT — Autonomous AI Software Engineering Platform

A production-oriented, multi-agent software engineering platform built with **FastAPI**, **LangGraph**, **SQLAlchemy**, **Alembic**, **PostgreSQL**, **Redis/Celery**, and **Next.js**. It transforms natural-language software requirements into structured PRDs, architecture blueprints, database schemas, backend/frontend code, isolated sandbox test runs, static security audits, code reviews, and human-approved GitHub pull requests.

---

## 1. Product Overview
AISOFT models a collaborative 10-agent engineering organization governed by an explicit persistent state machine and human-in-the-loop (HITL) approval gates. No generated code is silently deployed or merged without human sign-off.

## 2. Architecture
See [docs/architecture.md](docs/architecture.md) for the full Mermaid topology diagram and subsystem breakdown.

## 3. Features
- **10 Specialist Agents**: Manager, Product Manager, Software Architect, Database Engineer, Backend Developer, Frontend Developer, QA Engineer, Security Engineer, DevOps Engineer, and Code Reviewer ([docs/agents.md](docs/agents.md)).
- **Persistent LangGraph Orchestration**: SQL-backed `DatabaseCheckpointSaver` (`workflow_checkpoints` table) supporting interrupt/resume across restarts ([docs/workflow-lifecycle.md](docs/workflow-lifecycle.md)).
- **Parallel Dependency Execution**: Topological wave execution runs independent tasks (`backend`, `frontend`, `devops`) concurrently once `database` finishes.
- **Automated Testing & Self-Repair Loop**: Bounded retry loop (`max_retries`) feeding test failure logs back to repair agents before escalating to a human.
- **Isolated Sandbox Execution**: E2B Firecracker microVM adapter (`SANDBOX_MODE=e2b`) and explicitly-marked static validation mock adapter (`SANDBOX_MODE=mock`) that never executes untrusted code on the API host.
- **Human-in-the-Loop Governance**: Explicit interrupt checkpoints for requirement clarifications, retry escalations, GitHub PR creation, and PR merge approval.
- **Security & Observability**: Multi-tenant org isolation, JWT + RBAC (`admin`, `engineer`, `reviewer`, `viewer`), Fernet secret encryption, prompt-injection defense, sliding-window rate limiting, structured JSON logging, token/cost tracking, and SSE live event streaming.

## 4. Technology Stack
- **Backend**: Python 3.12+, FastAPI `0.115.6`, LangGraph `0.2.59`, Pydantic `2.10.3`, SQLAlchemy `2.0.36`, Alembic `1.14.0`, Celery `5.4.0`, Redis `5.2.1`, PostgreSQL `16` (with SQLite local dev/test support).
- **AI Adapters**: OpenAI `1.57.2`, Anthropic `0.40.0`, Google GenAI `0.3.0`, plus deterministic `MockLLMAdapter`.
- **Frontend**: Next.js `15.1.3`, React `19`, TypeScript `5.7`, Tailwind CSS `3.4`, Lucide icons, Vitest.
- **Infrastructure**: Docker, Docker Compose, GitHub Actions, E2B Code Interpreter `1.0.3`.

*Dependency pinning notes*: FastAPI `0.115.6` + Pydantic `2.10.3` + LangGraph `0.2.59` are pinned together for stable Python 3.12 compatibility and `langgraph.types.interrupt`/`Command` checkpoint semantics.

## 5. Project Structure
```text
├── .github/workflows/ci.yml
├── backend/
│   ├── app/
│   │   ├── api/routes/         # FastAPI REST & SSE endpoints
│   │   ├── agents/             # 10 specialist agents, prompts, schemas
│   │   ├── integrations/llm/   # OpenAI, Anthropic, Gemini, Mock router
│   │   ├── models/             # 16 normalized SQLAlchemy models
│   │   ├── observability/      # Structured JSON logs, SSE bus, metrics
│   │   ├── orchestration/      # LangGraph StateGraph, SQL checkpointer, HITL
│   │   ├── schemas/            # Pydantic request/response contracts
│   │   ├── security/           # JWT, PBKDF2, Fernet, prompt guard, rate limit
│   │   ├── services/           # Tenant-scoped business services & runner
│   │   ├── tools/              # MCP tool registry, sandbox, GitHub, VFS
│   │   └── workers/            # Celery app & durable workflow tasks
│   ├── migrations/             # Alembic migrations
│   ├── scripts/run_demo.py     # Key-free end-to-end demo script
│   └── tests/                  # Pytest unit, API, security & E2E tests
├── docs/                       # Architecture, agents, API, lifecycle, deploy
├── frontend/                   # Next.js 15 App Router dashboard
├── docker-compose.yml
└── .env.example
```

## 6. Prerequisites
- Python 3.12+
- Node.js 20+ / npm 10+
- Optional for containerized deployment: Docker & Docker Compose
- Optional for live execution: OpenAI / Anthropic / Gemini API key, E2B API key, GitHub PAT

## 7. Installation
```bash
# Backend
cd backend
python -m venv .venv
# Windows: .venv\Scripts\pip install -r requirements.txt
# Linux/macOS: .venv/bin/pip install -r requirements.txt

# Frontend
cd ../frontend
npm install
```

## 8. Environment Configuration
Copy `.env.example` to `.env` and adjust values. Full reference in [docs/environment.md](docs/environment.md).

## 9. Database Setup
```bash
cd backend
alembic upgrade head
```

## 10. Running the Backend
```bash
cd backend
# Windows: .venv\Scripts\uvicorn app.main:app --reload --port 8000
uvicorn app.main:app --reload --port 8000
```
Interactive OpenAPI docs: `http://localhost:8000/docs`.

## 11. Running the Frontend
```bash
cd frontend
npm run dev
```
Dashboard URL: `http://localhost:3000`.

## 12. Running Tests & Demo
```bash
# Backend tests (deterministic mock mode, no API keys needed)
cd backend
python -m pytest -v

# Backend linter
ruff check app tests

# End-to-end CLI demo
python scripts/run_demo.py

# Frontend tests & production build
cd ../frontend
npm test
npm run build
```

## 13. Docker Deployment
```bash
docker compose up --build -d
```

## 14. GitHub Integration Setup
Set `GITHUB_MODE=live` and configure `GITHUB_TOKEN` (or connect per-repo via `/api/v1/github/connect` in the UI). Tokens are Fernet-encrypted at rest and never injected into LLM prompts. PRs always default to `awaiting_human_merge`.

## 15. LLM Provider Setup
Set `LLM_MODE=live`, `DEFAULT_LLM_PROVIDER` (`openai`, `anthropic`, or `gemini`), and the matching API key via environment variables or the encrypted **Settings** page. Keep `LLM_MODE=mock` for zero-cost deterministic testing.

## 16. Sandbox Setup
Set `SANDBOX_MODE=e2b` and provide `E2B_API_KEY` to execute generated projects and tests inside disposable E2B Firecracker microVMs. Without an E2B key, `SANDBOX_MODE=mock` performs static AST validation and clearly marks `is_simulated=true`.

## 17. Troubleshooting
- **`ModuleNotFoundError: No module named 'app'`**: Run pytest with `python -m pytest` from `backend/`.
- **Live mode errors (`E2B_API_KEY` or `GitHub token` missing)**: Switch mode to `mock` or supply valid credentials in `.env` / Settings.
- **CORS issues**: Ensure `CORS_ORIGINS` includes your Next.js URL (`http://localhost:3000`).

## 18. Security Limitations
- The mock sandbox (`SANDBOX_MODE=mock`) only performs static AST checks; it does not execute untrusted runtime code or verify runtime dependency resolution.
- Development defaults in `.env.example` use placeholder `JWT_SECRET_KEY` and `ENCRYPTION_KEY` values that MUST be replaced in production.
- In-memory rate limiting and SSE event bus are single-process; multi-replica deployments should front with Redis-backed rate limiting and Redis Pub/Sub.

## 19. Production Hardening Checklist
See [docs/deployment.md](docs/deployment.md).

## 20. Future Roadmap
- Native Redis Pub/Sub fan-out for multi-replica SSE streaming.
- GitHub App installation token auto-rotation.
- Multi-file AST diff viewer and interactive Monaco editor in Code Workspace.
- Expanded language runtimes (Go, Rust) in E2B sandbox templates.
