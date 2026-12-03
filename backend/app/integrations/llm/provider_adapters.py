"""Live Anthropic and Google Gemini LLM adapters."""

import json
import time
from typing import Any, Type, TypeVar

import anthropic
from google import genai
from pydantic import BaseModel

from app.integrations.llm.base import LLMInvocationResult, estimate_cost_usd

TModel = TypeVar("TModel", bound=BaseModel)


def _extract_json_block(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 3:
            return "\n".join(lines[1:-1]).strip()
    return stripped


class AnthropicLLMAdapter:
    """Calls Anthropic Messages API for structured engineering outputs."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise RuntimeError("Anthropic API key is required for live Anthropic execution.")
        self._client = anthropic.Anthropic(api_key=api_key)

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[TModel],
        model_name: str = "claude-3-5-sonnet-latest",
        context: dict[str, Any] | None = None,
    ) -> LLMInvocationResult:
        started = time.perf_counter()
        schema_json = json.dumps(response_schema.model_json_schema())
        msg = self._client.messages.create(
            model=model_name,
            max_tokens=4096,
            system=f"{system_prompt}\n\nRespond ONLY with JSON matching:\n{schema_json}",
            messages=[{"role": "user", "content": user_prompt}],
            temperature=0.2,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        raw_text = "".join(block.text for block in msg.content if hasattr(block, "text"))
        parsed = response_schema.model_validate_json(_extract_json_block(raw_text))
        prompt_tokens = msg.usage.input_tokens if msg.usage else 0
        completion_tokens = msg.usage.output_tokens if msg.usage else 0
        return LLMInvocationResult(
            raw_text=raw_text,
            structured_output=parsed.model_dump(),
            provider="anthropic",
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=estimate_cost_usd(model_name, prompt_tokens, completion_tokens),
            latency_ms=elapsed_ms,
            is_mock=False,
        )


class GeminiLLMAdapter:
    """Calls Google Gemini API via google-genai SDK."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise RuntimeError("Gemini API key is required for live Gemini execution.")
        self._client = genai.Client(api_key=api_key)

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[TModel],
        model_name: str = "gemini-2.0-flash",
        context: dict[str, Any] | None = None,
    ) -> LLMInvocationResult:
        started = time.perf_counter()
        schema_json = json.dumps(response_schema.model_json_schema())
        prompt = (
            f"System:\n{system_prompt}\n\n"
            f"Return valid JSON matching:\n{schema_json}\n\n"
            f"User:\n{user_prompt}"
        )
        response = self._client.models.generate_content(
            model=model_name,
            contents=prompt,
            config={"response_mime_type": "application/json"},
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        raw_text = response.text or "{}"
        parsed = response_schema.model_validate_json(_extract_json_block(raw_text))
        usage = getattr(response, "usage_metadata", None)
        prompt_tokens = getattr(usage, "prompt_token_count", 0) or 0
        completion_tokens = getattr(usage, "candidates_token_count", 0) or 0
        return LLMInvocationResult(
            raw_text=raw_text,
            structured_output=parsed.model_dump(),
            provider="gemini",
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=estimate_cost_usd(model_name, prompt_tokens, completion_tokens),
            latency_ms=elapsed_ms,
            is_mock=False,
        )
