# Workflow Lifecycle & State Machine

## Lifecycle Stages

1. **`requirements_analysis`** (Product Manager): Extracts functional/non-functional requirements, detects missing details, produces user stories and acceptance criteria.
2. **`clarification_gate`** (Human-in-the-Loop Interrupt): Pauses workflow (`waiting_approval`) if critical ambiguities exist or requirement sign-off is required. Resumes when user approves or supplies answers.
3. **`architecture_design`** (Software Architect): Defines components, service boundaries, data flows, API contracts, and technical risks.
4. **`task_planning`** (Manager): Decomposes architecture into dependency-ordered tasks (`database` -> `backend`, `frontend`, `devops` -> `qa` -> `security` & `reviewer`).
5. **`specialist_execution`** (Database, Backend, Frontend, DevOps): Executes ready tasks in dependency-aware parallel batches, writing artifacts into the project workspace.
6. **`sandbox_testing`** (QA Engineer + Sandbox): Generates tests, provisions isolated sandbox (or explicitly flagged mock), installs dependencies, runs automated tests.
7. **`debug_and_repair`** (Self-Repair Loop): On test failure, collects logs and failing files, invokes debugging repair pass, patches files, re-runs tests up to `max_retries`. Escalates to human if retries are exhausted.
8. **`security_and_code_review`** (Security Engineer + Code Reviewer): Runs static security audit and maintainability/architecture review in parallel.
9. **`quality_gate`** (Manager): Evaluates test pass status, critical/high security findings, and reviewer verdict.
10. **`human_approval_gate`** (HITL Interrupt): Pauses workflow (`waiting_approval`) before external GitHub publishing. User can **Approve**, **Request Changes** (loops back to repair), or **Reject**.
11. **`github_publish`** (GitHub Integration): Creates feature branch, commits generated files, opens Pull Request with test & security summary. Never auto-merges.
12. **`completed`** / **`failed`**: Persists final state, metrics, and audit trail.
