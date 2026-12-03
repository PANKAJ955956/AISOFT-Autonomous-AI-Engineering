# Environment Variable Reference

| Variable | Default | Description |
| :--- | :--- | :--- |
| `APP_ENV` | `development` | Environment identifier (`development`, `staging`, `production`) |
| `JWT_SECRET_KEY` | dev fallback | Strong random secret used to sign JWT tokens (must override in prod) |
| `ENCRYPTION_KEY` | derived fallback | 44-char base64 Fernet key for encrypting stored API keys & GitHub tokens |
| `DATABASE_URL` | `sqlite:///./aisoft_local.db` | SQLAlchemy DB URL (`postgresql+psycopg://...` in Docker/production) |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis URL for Celery broker |
| `WORKFLOW_DISPATCH_MODE` | `inline` | `celery` for durable background workers; `inline` for local dev/tests |
| `LLM_MODE` | `mock` | `mock` for deterministic key-free runs; `live` to call provider APIs |
| `DEFAULT_LLM_PROVIDER` | `openai` | `openai`, `anthropic`, `gemini`, or `mock` |
| `DEFAULT_LLM_MODEL` | `gpt-4o-mini` | Target model identifier |
| `OPENAI_API_KEY` | empty | OpenAI API key (when `LLM_MODE=live`) |
| `ANTHROPIC_API_KEY` | empty | Anthropic API key |
| `GEMINI_API_KEY` | empty | Google Gemini API key |
| `SANDBOX_MODE` | `mock` | `e2b` for Firecracker microVMs; `mock` for explicitly flagged static mock |
| `E2B_API_KEY` | empty | E2B API key required when `SANDBOX_MODE=e2b` |
| `GITHUB_MODE` | `mock` | `live` for GitHub REST API; `mock` for explicitly flagged simulated PRs |
| `GITHUB_TOKEN` | empty | Fine-grained PAT / GitHub App installation token |
| `DEFAULT_MAX_RETRIES` | `3` | Maximum automated self-repair iterations per workflow |
| `DEFAULT_BUDGET_LIMIT_USD` | `10.0` | Hard cost ceiling per workflow run |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api/v1` | Backend API base URL used by Next.js frontend |
