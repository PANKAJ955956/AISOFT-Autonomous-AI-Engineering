"""LLM Router handling provider selection, budgets, and explicit mock vs live mode."""

from typing import Any, Type, TypeVar

from pydantic import BaseModel

from app.config import get_settings
from app.integrations.llm.base import LLMAdapter, LLMInvocationResult
from app.integrations.llm.mock_adapter import MockLLMAdapter
from app.integrations.llm.openai_adapter import OpenAILLMAdapter
from app.integrations.llm.provider_adapters import AnthropicLLMAdapter, GeminiLLMAdapter

TModel = TypeVar("TModel", bound=BaseModel)


class BudgetExceededError(RuntimeError):
    """Raised when a workflow exceeds its configured USD cost budget."""


class LLMRouter:
    """Routes structured generation calls to configured LLM providers or deterministic mock."""

    def __init__(
        self,
        *,
        llm_mode: str | None = None,
        provider: str | None = None,
        model_name: str | None = None,
        openai_api_key: str | None = None,
        anthropic_api_key: str | None = None,
        gemini_api_key: str | None = None,
    ) -> None:
        settings = get_settings()
        self.llm_mode = llm_mode or settings.llm_mode
        self.provider = provider or settings.default_llm_provider
        self.model_name = model_name or settings.default_llm_model
        self.openai_api_key = openai_api_key or settings.openai_api_key
        self.anthropic_api_key = anthropic_api_key or settings.anthropic_api_key
        self.gemini_api_key = gemini_api_key or settings.gemini_api_key

    def _get_adapter(self, provider_override: str | None = None) -> LLMAdapter:
        if self.llm_mode == "mock" or (provider_override or self.provider) == "mock":
            return MockLLMAdapter()

        active_provider = provider_override or self.provider
        if active_provider == "openai":
            return OpenAILLMAdapter(api_key=self.openai_api_key)
        if active_provider == "anthropic":
            return AnthropicLLMAdapter(api_key=self.anthropic_api_key)
        if active_provider == "gemini":
            return GeminiLLMAdapter(api_key=self.gemini_api_key)
        raise RuntimeError(f"Unsupported LLM provider: {active_provider}")

    def invoke(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[TModel],
        current_cost_usd: float = 0.0,
        budget_limit_usd: float = 10.0,
        provider_override: str | None = None,
        model_override: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> LLMInvocationResult:
        if current_cost_usd >= budget_limit_usd:
            raise BudgetExceededError(
                f"Workflow budget exceeded (${current_cost_usd:.4f} >= ${budget_limit_usd:.4f})."
            )
        adapter = self._get_adapter(provider_override=provider_override)
        target_model = model_override or self.model_name
        return adapter.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=response_schema,
            model_name=target_model,
            context=context,
        )
