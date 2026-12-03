"""Application configuration powered by Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven application configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Core
    app_name: str = "AISOFT Autonomous Engineering Platform"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    # Security
    jwt_secret_key: str = "dev-insecure-jwt-secret-change-in-production-32chars"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 120
    encryption_key: str = ""
    rate_limit_requests_per_minute: int = 180

    # Database
    database_url: str = "sqlite:///./aisoft_local.db"

    # Redis & Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    workflow_dispatch_mode: Literal["inline", "celery"] = "inline"

    # LLM Providers
    llm_mode: Literal["mock", "live"] = "mock"
    default_llm_provider: Literal["openai", "anthropic", "gemini", "mock"] = "openai"
    default_llm_model: str = "gpt-4o-mini"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""

    # Execution Budgets & Safety
    default_max_retries: int = 3
    default_workflow_timeout_seconds: int = 900
    default_budget_limit_usd: float = 10.0

    # Sandbox
    sandbox_mode: Literal["mock", "e2b"] = "mock"
    e2b_api_key: str = ""
    sandbox_template: str = "base"
    sandbox_timeout_seconds: int = 120
    sandbox_max_memory_mb: int = 1024

    # GitHub
    github_mode: Literal["mock", "live"] = "mock"
    github_token: str = ""
    github_app_id: str = ""
    github_app_private_key: str = ""
    github_api_base_url: str = "https://api.github.com"

    # Workspace storage root for generated project previews
    generated_workspace_root: str = "./generated_workspaces"


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
