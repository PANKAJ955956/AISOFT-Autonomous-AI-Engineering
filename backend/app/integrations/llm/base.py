"""Base types and protocol for multi-provider LLM adapters."""

from dataclasses import dataclass, field
from typing import Any, Protocol, Type, TypeVar

from pydantic import BaseModel

TModel = TypeVar("TModel", bound=BaseModel)

# Approximate USD per 1K tokens for cost estimation
MODEL_PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.00015, 0.00060),
    "gpt-4o": (0.0025, 0.0100),
    "claude-3-5-sonnet-latest": (0.0030, 0.0150),
    "claude-3-5-haiku-latest": (0.0008, 0.0040),
    "gemini-2.0-flash": (0.0001, 0.0004),
    "gemini-2.5-pro": (0.00125, 0.0050),
    "deterministic-mock-v1": (0.0, 0.0),
}


def estimate_cost_usd(model_name: str, prompt_tokens: int, completion_tokens: int) -> float:
    in_price, out_price = MODEL_PRICING_PER_1K.get(model_name, (0.0005, 0.0015))
    return round((prompt_tokens / 1000.0) * in_price + (completion_tokens / 1000.0) * out_price, 6)


@dataclass
class LLMInvocationResult:
    raw_text: str
    structured_output: dict[str, Any]
    provider: str
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    latency_ms: int
    is_mock: bool
    metadata: dict[str, Any] = field(default_factory=dict)


class LLMAdapter(Protocol):
    """Protocol implemented by OpenAI, Anthropic, Gemini, and Deterministic Mock adapters."""

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[TModel],
        model_name: str,
        context: dict[str, Any] | None = None,
    ) -> LLMInvocationResult:
        ...
