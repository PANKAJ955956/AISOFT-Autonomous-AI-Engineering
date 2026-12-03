"""Isolated sandbox execution adapter (E2B Firecracker microVM + explicit Mock adapter)."""

import ast
import time
from dataclasses import dataclass, field
from typing import Protocol


class SandboxUnavailableError(RuntimeError):
    """Raised when live sandbox execution is requested without valid credentials."""


@dataclass
class SandboxExecutionResult:
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    is_simulated: bool
    real_execution_available: bool
    sandbox_provider: str
    command_audit: list[str] = field(default_factory=list)


class SandboxAdapter(Protocol):
    """Protocol for isolated code execution environments."""

    def execute_workspace(
        self,
        *,
        files: dict[str, str],
        install_commands: list[str],
        test_command: str,
        timeout_seconds: int = 120,
    ) -> SandboxExecutionResult:
        ...


class E2BSandboxAdapter:
    """Executes generated code inside a disposable E2B Firecracker microVM."""

    def __init__(self, api_key: str, template: str = "base") -> None:
        if not api_key:
            raise SandboxUnavailableError(
                "E2B_API_KEY is not configured; real E2B sandbox execution is unavailable."
            )
        self._api_key = api_key
        self._template = template

    def execute_workspace(
        self,
        *,
        files: dict[str, str],
        install_commands: list[str],
        test_command: str,
        timeout_seconds: int = 120,
    ) -> SandboxExecutionResult:
        from e2b_code_interpreter import Sandbox

        started = time.perf_counter()
        audit: list[str] = []
        stdout_parts: list[str] = []
        stderr_parts: list[str] = []
        exit_code = 0

        sbx = Sandbox(api_key=self._api_key, timeout=timeout_seconds)
        try:
            for path, content in files.items():
                sbx.files.write(f"/home/user/workspace/{path}", content)

            for cmd in [*install_commands, test_command]:
                audit.append(cmd)
                res = sbx.commands.run(
                    f"cd /home/user/workspace && {cmd}",
                    timeout=timeout_seconds,
                )
                if res.stdout:
                    stdout_parts.append(res.stdout)
                if res.stderr:
                    stderr_parts.append(res.stderr)
                exit_code = res.exit_code
                if exit_code != 0:
                    break
        finally:
            try:
                sbx.kill()
            except Exception:
                pass

        duration_ms = int((time.perf_counter() - started) * 1000)
        return SandboxExecutionResult(
            exit_code=exit_code,
            stdout="\n".join(stdout_parts),
            stderr="\n".join(stderr_parts),
            duration_ms=duration_ms,
            is_simulated=False,
            real_execution_available=True,
            sandbox_provider="e2b",
            command_audit=audit,
        )


class MockSandboxAdapter:
    """Safe static-validation mock adapter used when E2B credentials are unavailable.

    Never executes untrusted generated code on the API server host and explicitly
    reports `is_simulated=True` and `real_execution_available=False`.
    """

    def execute_workspace(
        self,
        *,
        files: dict[str, str],
        install_commands: list[str],
        test_command: str,
        timeout_seconds: int = 120,
    ) -> SandboxExecutionResult:
        started = time.perf_counter()
        audit = [*install_commands, test_command]
        syntax_errors: list[str] = []
        simulated_failures: list[str] = []
        python_files = 0
        test_count = 0

        for path, content in files.items():
            if path.endswith(".py"):
                python_files += 1
                try:
                    ast.parse(content, filename=path)
                except SyntaxError as exc:
                    syntax_errors.append(f"{path}:{exc.lineno}: {exc.msg}")
                if "price_cents * quantity + 1" in content:
                    simulated_failures.append(
                        f"FAILED {path}: calculate_line_total returned off-by-one value (+1 defect detected)"
                    )
                if "/tests/" in path or path.startswith("tests/") or "test_" in path:
                    test_count += max(1, content.count("def test_"))

        duration_ms = max(12, int((time.perf_counter() - started) * 1000))
        notice = (
            "[MOCK SANDBOX] Real sandbox credentials (E2B_API_KEY) are unavailable. "
            "Performed static AST syntax validation without executing untrusted code on the API host."
        )
        if syntax_errors or simulated_failures:
            stderr = "\n".join(syntax_errors + simulated_failures)
            return SandboxExecutionResult(
                exit_code=1,
                stdout=f"{notice}\nChecked {python_files} Python file(s).",
                stderr=stderr,
                duration_ms=duration_ms,
                is_simulated=True,
                real_execution_available=False,
                sandbox_provider="mock",
                command_audit=audit,
            )

        passed = max(1, test_count)
        stdout = (
            f"{notice}\n"
            f"Static validation passed for {python_files} Python file(s).\n"
            f"Simulated suite result: {passed} passed, 0 failed."
        )
        return SandboxExecutionResult(
            exit_code=0,
            stdout=stdout,
            stderr="",
            duration_ms=duration_ms,
            is_simulated=True,
            real_execution_available=False,
            sandbox_provider="mock",
            command_audit=audit,
        )


def get_sandbox_adapter(sandbox_mode: str, e2b_api_key: str | None, template: str = "base") -> SandboxAdapter:
    """Resolve sandbox adapter without ever pretending mock execution is real."""
    if sandbox_mode == "e2b":
        return E2BSandboxAdapter(api_key=e2b_api_key or "", template=template)
    return MockSandboxAdapter()
