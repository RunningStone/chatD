"""Unit tests for tool registry."""

import pytest

from chatD.tools import (
    DuplicateToolError,
    ITool,
    ParameterSchema,
    ToolNotFoundError,
    ToolRegistry,
    ToolResult,
)


class MockTool(ITool):
    """Mock tool for testing."""

    def __init__(self, name: str = "mock_tool"):
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return "A mock tool for testing"

    @property
    def parameters(self) -> ParameterSchema:
        return ParameterSchema(
            type="object",
            properties={"param1": {"type": "string"}},
            required=["param1"],
        )

    def execute(self, params: dict) -> ToolResult:
        return ToolResult(success=True, output="mock output")


class TestToolRegistry:
    """Test tool registry."""

    @pytest.fixture(autouse=True)
    def reset_registry(self):
        """Reset registry before each test."""
        ToolRegistry.reset()
        yield
        ToolRegistry.reset()

    def test_register_tool(self):
        """Test registering a tool."""
        registry = ToolRegistry.get_instance()
        tool = MockTool("test_tool")

        registry.register(tool)

        assert registry.has_tool("test_tool")
        assert registry.get("test_tool") == tool

    def test_register_duplicate(self):
        """Test registering duplicate tool name."""
        registry = ToolRegistry.get_instance()
        tool1 = MockTool("test_tool")
        tool2 = MockTool("test_tool")

        registry.register(tool1)

        with pytest.raises(DuplicateToolError):
            registry.register(tool2, allow_override=False)

    def test_register_duplicate_with_override(self):
        """Test overriding existing tool."""
        registry = ToolRegistry.get_instance()
        tool1 = MockTool("test_tool")
        tool2 = MockTool("test_tool")

        registry.register(tool1)
        registry.register(tool2, allow_override=True)

        # Should have the new tool
        assert registry.get("test_tool") == tool2

    def test_unregister_existing(self):
        """Test unregistering an existing tool."""
        registry = ToolRegistry.get_instance()
        tool = MockTool("test_tool")

        registry.register(tool)
        registry.unregister("test_tool")

        assert not registry.has_tool("test_tool")

    def test_unregister_nonexistent(self):
        """Test unregistering non-existent tool."""
        registry = ToolRegistry.get_instance()

        with pytest.raises(ToolNotFoundError):
            registry.unregister("nonexistent")

    def test_get_existing(self):
        """Test getting an existing tool."""
        registry = ToolRegistry.get_instance()
        tool = MockTool("test_tool")

        registry.register(tool)

        retrieved = registry.get("test_tool")
        assert retrieved == tool

    def test_get_nonexistent(self):
        """Test getting non-existent tool."""
        registry = ToolRegistry.get_instance()

        result = registry.get("nonexistent")
        assert result is None

    def test_list_tools_empty(self):
        """Test listing tools when registry is empty."""
        registry = ToolRegistry.get_instance()

        tools = registry.list_tools()
        assert len(tools) == 0

    def test_list_tools_multiple(self):
        """Test listing multiple tools."""
        registry = ToolRegistry.get_instance()

        for i in range(3):
            tool = MockTool(f"tool_{i}")
            registry.register(tool)

        tools = registry.list_tools()
        assert len(tools) == 3
        assert "tool_0" in tools
        assert "tool_1" in tools
        assert "tool_2" in tools

    def test_get_tool_schemas(self):
        """Test getting JSON schemas for all tools."""
        registry = ToolRegistry.get_instance()

        tool1 = MockTool("tool_1")
        tool2 = MockTool("tool_2")
        registry.register(tool1)
        registry.register(tool2)

        schemas = registry.get_tool_schemas()
        assert len(schemas) == 2

        schema_names = {s["name"] for s in schemas}
        assert "tool_1" in schema_names
        assert "tool_2" in schema_names

    def test_singleton_instance(self):
        """Test that registry is singleton."""
        registry1 = ToolRegistry.get_instance()
        registry2 = ToolRegistry.get_instance()

        assert registry1 is registry2

    def test_clear(self):
        """Test clearing all tools."""
        registry = ToolRegistry.get_instance()

        for i in range(3):
            tool = MockTool(f"tool_{i}")
            registry.register(tool)

        registry.clear()

        assert len(registry.list_tools()) == 0
