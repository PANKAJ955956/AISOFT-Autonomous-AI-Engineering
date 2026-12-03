"""MCP-compatible tool abstraction with strict per-agent permission enforcement."""

from dataclasses import dataclass
from typing import Any, Callable


class ToolPermissionError(PermissionError):
    """Raised when an agent attempts to invoke a tool outside its allowlist."""


@dataclass(frozen=True)
class MCPToolDefinition:
    """MCP-compatible tool metadata descriptor."""

    name: str
    description: str
    input_schema: dict[str, Any]
    required_permission: str


@dataclass
class ToolInvocationRecord:
    tool_name: str
    agent_role: str
    allowed: bool
    arguments_summary: str
    result_summary: str


class MCPToolRegistry:
    """Central registry enforcing least-privilege agent tool permissions."""

    def __init__(self) -> None:
        self._tools: dict[str, tuple[MCPToolDefinition, Callable[..., Any]]] = {}
        self.audit_trail: list[ToolInvocationRecord] = []

    def register(self, definition: MCPToolDefinition, handler: Callable[..., Any]) -> None:
        self._tools[definition.name] = (definition, handler)

    def list_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": defn.name,
                "description": defn.description,
                "inputSchema": defn.input_schema,
                "requiredPermission": defn.required_permission,
            }
            for defn, _ in self._tools.values()
        ]

    def call_tool(
        self,
        *,
        tool_name: str,
        agent_role: str,
        allowed_permissions: list[str],
        arguments: dict[str, Any],
    ) -> Any:
        if tool_name not in self._tools:
            raise KeyError(f"Unknown MCP tool: {tool_name}")
        defn, handler = self._tools[tool_name]
        if defn.required_permission not in allowed_permissions:
            self.audit_trail.append(
                ToolInvocationRecord(
                    tool_name=tool_name,
                    agent_role=agent_role,
                    allowed=False,
                    arguments_summary=str(list(arguments.keys())),
                    result_summary="DENIED",
                )
            )
            raise ToolPermissionError(
                f"Agent '{agent_role}' lacks permission '{defn.required_permission}' for '{tool_name}'."
            )
        result = handler(**arguments)
        self.audit_trail.append(
            ToolInvocationRecord(
                tool_name=tool_name,
                agent_role=agent_role,
                allowed=True,
                arguments_summary=str(list(arguments.keys())),
                result_summary="OK",
            )
        )
        return result
