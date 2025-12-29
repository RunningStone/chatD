"""Tool registry for managing available tools."""

from __future__ import annotations

from typing import Dict, List, Optional

from .types import ITool


class DuplicateToolError(Exception):
    """Tool with this name already registered."""

    pass


class ToolNotFoundError(Exception):
    """Tool not found in registry."""

    pass


class ToolRegistry:
    """Registry for managing tools."""

    _instance: Optional[ToolRegistry] = None

    def __init__(self):
        """Initialize tool registry."""
        self._tools: Dict[str, ITool] = {}

    @classmethod
    def get_instance(cls) -> ToolRegistry:
        """Get singleton instance.

        Returns:
            ToolRegistry instance
        """
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Reset singleton instance (useful for testing)."""
        cls._instance = None

    def register(self, tool: ITool, allow_override: bool = False) -> None:
        """Register a tool.

        Args:
            tool: Tool to register
            allow_override: If True, allow overriding existing tool

        Raises:
            DuplicateToolError: If tool name already exists and allow_override is False
        """
        if tool.name in self._tools and not allow_override:
            raise DuplicateToolError(f"Tool '{tool.name}' already registered")

        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        """Unregister a tool.

        Args:
            name: Tool name to unregister

        Raises:
            ToolNotFoundError: If tool not found
        """
        if name not in self._tools:
            raise ToolNotFoundError(f"Tool '{name}' not found")

        del self._tools[name]

    def get(self, name: str) -> Optional[ITool]:
        """Get a tool by name.

        Args:
            name: Tool name

        Returns:
            Tool instance or None if not found
        """
        return self._tools.get(name)

    def list_tools(self) -> List[str]:
        """List all registered tool names.

        Returns:
            List of tool names
        """
        return list(self._tools.keys())

    def get_tool_schemas(self) -> List[Dict]:
        """Get JSON schemas for all registered tools.

        Returns:
            List of tool schemas
        """
        return [tool.to_schema() for tool in self._tools.values()]

    def has_tool(self, name: str) -> bool:
        """Check if a tool is registered.

        Args:
            name: Tool name

        Returns:
            True if tool exists
        """
        return name in self._tools

    def clear(self) -> None:
        """Clear all registered tools."""
        self._tools.clear()
