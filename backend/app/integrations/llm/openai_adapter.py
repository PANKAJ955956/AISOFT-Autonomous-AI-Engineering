"""Live OpenAI LLM adapter with structured JSON schema output."""

import json
import time
from typing import Any, Type, TypeVar

from openai import OpenAI
from pydantic import BaseModel

from app.integrations.llm.base import LLMInvocationResult, estimate_cost_usd

TModel = TypeVar("TModel", bound=BaseModel)


class OpenAILLMAdapter:
    """Calls OpenAI Chat Completions API with JSON schema enforcement."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise RuntimeError("OpenAI API key is required for live OpenAI execution.")
        self._client = OpenAI(api_key=api_key)

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[TModel],
        model_name: str = "gpt-4o-mini",
        context: dict[str, Any] | None = None,
    ) -> LLMInvocationResult:
        started = time.perf_counter()
        schema_json = json.dumps(response_schema.model_json_schema())
        completion = self._client.chat.completions.create(
            model=model_name,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"{system_prompt}\n\n"
                        f"You MUST respond with valid JSON matching this schema:\n{schema_json}"
                    ),
                },
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        raw_text = completion.choices[0].message.content or "{}"
        parsed = response_schema.model_validate_json(raw_text)
        usage = completion.usage
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0
        return LLMInvocationResult(
            raw_text=raw_text,
            structured_output=parsed.model_dump(),
            provider="openai",
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=estimate_cost_usd(model_name, prompt_tokens, completion_tokens),
            latency_ms=elapsed_ms,
            is_mock=False,
        )
