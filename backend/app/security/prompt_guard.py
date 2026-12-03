"""Prompt-injection defense and untrusted content sanitization."""

import re
from dataclasses import dataclass

_INJECTION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions?"), "[REDACTED_OVERRIDE_ATTEMPT]"),
    (re.compile(r"(?i)disregard\s+(system|developer)\s+prompt"), "[REDACTED_OVERRIDE_ATTEMPT]"),
    (re.compile(r"(?i)you\s+are\s+now\s+(in\s+)?developer\s+mode"), "[REDACTED_OVERRIDE_ATTEMPT]"),
    (re.compile(r"(?i)(reveal|print|dump|exfiltrate)\s+(the\s+)?(api[_\s]?key|secret|token|password|env)"), "[REDACTED_EXFIL_ATTEMPT]"),
    (re.compile(r"(?i)execute\s+rm\s+-rf\s+/"), "[REDACTED_DESTRUCTIVE_CMD]"),
]

_SECRET_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"sk-[A-Za-z0-9\-_]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"e2b_[A-Za-z0-9]{16,}"),
]


@dataclass
class SanitizationResult:
    sanitized_text: str
    flagged_patterns: int


def sanitize_untrusted_input(text: str, max_length: int = 20000) -> SanitizationResult:
    """Sanitize untrusted user/repo text before embedding in agent prompts."""
    if not text:
        return SanitizationResult(sanitized_text="", flagged_patterns=0)
    cleaned = text[:max_length]
    flags = 0
    for pattern, replacement in _INJECTION_PATTERNS:
        cleaned, count = pattern.subn(replacement, cleaned)
        flags += count
    return SanitizationResult(sanitized_text=cleaned, flagged_patterns=flags)


def redact_secrets(text: str) -> str:
    """Redact credential-like tokens from logs, prompts, and outputs."""
    if not text:
        return ""
    masked = text
    for pattern in _SECRET_PATTERNS:
        masked = pattern.sub("[REDACTED_SECRET]", masked)
    return masked


def wrap_untrusted_block(label: str, content: str) -> str:
    """Delimit untrusted input clearly so models treat it strictly as data."""
    res = sanitize_untrusted_input(content)
    return (
        f"<untrusted_data source=\"{label}\" flagged_injections=\"{res.flagged_patterns}\">\n"
        f"{res.sanitized_text}\n"
        f"</untrusted_data>"
    )
