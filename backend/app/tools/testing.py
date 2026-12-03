"""Automated testing tool wrapping SandboxAdapter and summarizing results."""

import re
from dataclasses import dataclass

from app.tools.sandbox import SandboxAdapter, SandboxExecutionResult


@dataclass
class ParsedTestReport:
    suite_name: str
    framework: str
    passed: bool
    total_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    duration_ms: int
    stdout: str
    stderr: str
    is_simulated: bool
    sandbox_provider: str
    command_audit: list[str]


def run_sandbox_tests(
    *,
    adapter: SandboxAdapter,
    files: dict[str, str],
    timeout_seconds: int = 120,
) -> ParsedTestReport:
    """Execute tests in isolated sandbox (or explicitly flagged mock) and parse counts."""
    has_tests = any("test_" in p or p.endswith(".test.ts") for p in files)
    if not has_tests:
        return ParsedTestReport(
            suite_name="generated-suite",
            framework="pytest",
            passed=False,
            total_tests=0,
            passed_tests=0,
            failed_tests=1,
            skipped_tests=0,
            duration_ms=1,
            stdout="",
            stderr="No test files were generated in workspace.",
            is_simulated=True,
            sandbox_provider="none",
            command_audit=[],
        )

    result: SandboxExecutionResult = adapter.execute_workspace(
        files=files,
        install_commands=["pip install -q fastapi pydantic pytest"],
        test_command="pytest -q",
        timeout_seconds=timeout_seconds,
    )
    passed_match = re.search(r"(\d+)\s+passed", result.stdout)
    failed_match = re.search(r"(\d+)\s+failed", result.stdout + "\n" + result.stderr)

    passed_count = int(passed_match.group(1)) if passed_match else (1 if result.exit_code == 0 else 0)
    failed_count = int(failed_match.group(1)) if failed_match else (0 if result.exit_code == 0 else 1)
    total = passed_count + failed_count

    return ParsedTestReport(
        suite_name="automated-sandbox-suite",
        framework="pytest",
        passed=result.exit_code == 0,
        total_tests=total,
        passed_tests=passed_count,
        failed_tests=failed_count,
        skipped_tests=0,
        duration_ms=result.duration_ms,
        stdout=result.stdout,
        stderr=result.stderr,
        is_simulated=result.is_simulated,
        sandbox_provider=result.sandbox_provider,
        command_audit=result.command_audit,
    )
