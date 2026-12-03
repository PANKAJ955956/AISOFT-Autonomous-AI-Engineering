# System Architecture

## 1. Overview
AISOFT is a multi-agent autonomous software engineering platform built on **FastAPI**, **LangGraph**, **SQLAlchemy/Alembic**, **PostgreSQL**, **Redis/Celery**, and **Next.js**. It transforms natural-language software requirements into structured specifications, architectural blueprints, modular source code, automated test suites, security reviews, and human-approved GitHub pull requests.

## 2. High-Level Architecture Diagram

```mermaid
flowchart TB
    User["Engineering User / Browser"] -->|"HTTPS / REST + SSE"| NextJS["Next.js Dashboard (TypeScript + Tailwind)"]
    NextJS -->|"JWT + RBAC API"| FastAPI["FastAPI Backend"]

    subgraph Security["Security & Governance Layer"]
        Auth["JWT Auth + RBAC"]
        Guard["Prompt Injection Guard"]
        Enc["Fernet Secret Vault"]
        Rate["Sliding-Window Rate Limiter"]
    end

    FastAPI --> Security
    FastAPI -->|"Enqueue Durable Jobs"| Celery["Celery Worker + Redis Broker"]
    FastAPI -->|"Live Events (SSE)"| EventBus["Observability & Event Bus"]
    Celery -->|"Execute State Machine"| LangGraph["LangGraph Orchestrator"]

    subgraph Agents["10 Specialist Agents"]
        Mgr["Manager Agent"]
        PM["Product Manager"]
        Arch["Software Architect"]
        DB["Database Engineer"]
        BE["Backend Developer"]
        FE["Frontend Developer"]
        QA["QA Engineer"]
        Sec["Security Engineer"]
        DevOps["DevOps Engineer"]
        Rev["Code Reviewer"]
    end

    LangGraph --> Agents
    LangGraph <-->|"Save/Resume State"| Postgres[("PostgreSQL (Models + Checkpoints)")]
    LangGraph -->|"LLM Abstraction + Cost Tracker"| LLMs["OpenAI / Anthropic / Gemini / Deterministic Mock"]
    QA & BE & FE -->|"Isolated Execution"| Sandbox["Sandbox Adapter (E2B / Explicitly-Marked Mock)"]
    Mgr -->|"Human Interrupt Gate"| Approval["Approval Service (HITL)"]
    Mgr -->|"Approved Publish Only"| GitHub["GitHub Adapter (REST API / Mock)"]
```

## 3. Core Subsystems

### 3.1 Multi-Agent Orchestration (`backend/app/orchestration/`)
- Explicit `langgraph.graph.StateGraph` state machine with typed `EngineeringWorkflowState`.
- Persistent checkpointing backed by the `workflow_checkpoints` table (`DatabaseCheckpointSaver`) so workflows survive worker restarts and pause cleanly at human-in-the-loop (HITL) interrupts.
- Parallel task fan-out for independent implementation tasks (`database` -> `backend` & `frontend` & `devops` when dependencies are satisfied).
- Bounded self-repair retry loop (`max_retries`) with escalation to human review if automated fixes fail.

### 3.2 Security & Tenant Isolation
- Organization-scoped multi-tenancy enforced at the repository/service layer (`organization_id` filters on every project/workflow/artifact query).
- Role-based access control (`admin`, `engineer`, `reviewer`, `viewer`).
- Prompt-injection sanitizer stripping/escaping instruction-override payloads in user specs and retrieved repository files.
- Fernet symmetric encryption at rest for stored GitHub tokens and provider API keys.
- Never auto-merges PRs or runs untrusted generated code on the host API process.

### 3.3 Sandbox & GitHub Adapters
- **Sandbox (`E2BSandboxAdapter` / `MockSandboxAdapter`)**: Executes dependency installation, builds, and tests in isolated E2B Firecracker microVMs when `SANDBOX_MODE=e2b` and `E2B_API_KEY` are configured. Otherwise uses `MockSandboxAdapter`, setting `is_simulated=True` and `real_execution_available=False` in every result and UI badge.
- **GitHub (`LiveGitHubAdapter` / `MockGitHubAdapter`)**: Creates feature branches, commits files, and opens pull requests with attached test & security summaries when `GITHUB_MODE=live` and credentials exist; otherwise records simulated branch/PR payloads clearly marked `is_simulated=True`.
