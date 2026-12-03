# Production Deployment, Monitoring & Recovery Guide

## 1. Docker Compose Stack
Start PostgreSQL, Redis, FastAPI backend (with automatic `alembic upgrade head`), Celery worker, and Next.js frontend:
```bash
cp .env.example .env
# Edit .env with strong JWT_SECRET_KEY, ENCRYPTION_KEY, and live credentials if desired
docker compose up --build -d
```

## 2. Production Hardening Checklist
- Set `APP_ENV=production` and `DEBUG=false`.
- Generate unique `JWT_SECRET_KEY` and `ENCRYPTION_KEY` stored in a secret manager (Vault / AWS Secrets Manager / GCP Secret Manager).
- Restrict `CORS_ORIGINS` to your production dashboard HTTPS domain.
- Run `WORKFLOW_DISPATCH_MODE=celery` with multiple Celery worker replicas and PostgreSQL 16 + Redis 7 behind TLS.
- Set `SANDBOX_MODE=e2b` with `E2B_API_KEY` so untrusted generated code executes strictly inside disposable Firecracker microVMs.
- Keep `GITHUB_MODE=live` with fine-grained least-privilege repository tokens; never grant auto-merge permissions.

## 3. Logging & Monitoring
- FastAPI emits structured JSON logs with automatic secret redaction (`backend/app/observability/logging.py`).
- Aggregate container stdout/stderr in Datadog, Loki, or Cloud Logging.
- Monitor `/api/v1/health` and `/api/v1/metrics/dashboard` for failed workflow spikes or unexpected USD spend.

## 4. Backup & Recovery
- Schedule daily logical backups (`pg_dump -Fc`) and WAL archiving for PostgreSQL `aisoft_db`.
- Because LangGraph state is checkpointed to `workflow_checkpoints` in PostgreSQL at every node transition, interrupted workflows can resume safely after database/worker recovery.
