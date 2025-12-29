"""Tool layer data types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class ToolResult:
    """Result of tool execution."""

    success: bool
    output: str
    error: str | None = None
    execution_time_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ParameterSchema:
    """JSON Schema for tool parameters."""

    type: str = "object"
    properties: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    required: list[str] = field(default_factory=list)
    description: str = ""


class ITool(ABC):
    """Tool interface."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Tool description."""
        pass

    @property
    @abstractmethod
    def parameters(self) -> ParameterSchema:
        """Tool parameters schema."""
        pass

    @property
    def requires_confirmation(self) -> bool:
        """Whether this tool requires user confirmation.

        Returns:
            True if confirmation is needed
        """
        return False

    @abstractmethod
    def execute(self, params: Dict[str, Any]) -> ToolResult:
        """Execute the tool with given parameters.

        Args:
            params: Tool parameters

        Returns:
            ToolResult with execution outcome
        """
        pass

    def validate_params(self, params: Dict[str, Any]) -> bool:
        """Validate tool parameters.

        Args:
            params: Parameters to validate

        Returns:
            True if parameters are valid
        """
        # Check required parameters
        for required_param in self.parameters.required:
            if required_param not in params:
                return False

        # Check parameter types (basic validation)
        for param_name, param_value in params.items():
            if param_name in self.parameters.properties:
                expected_type = self.parameters.properties[param_name].get("type")
                if expected_type and not self._check_type(param_value, expected_type):
                    return False

        return True

    def _check_type(self, value: Any, expected_type: str) -> bool:
        """Check if value matches expected JSON schema type.

        Args:
            value: Value to check
            expected_type: Expected JSON schema type

        Returns:
            True if type matches
        """
        type_map = {
            "string": str,
            "number": (int, float),
            "integer": int,
            "boolean": bool,
            "array": list,
            "object": dict,
        }

        if expected_type not in type_map:
            return True  # Unknown type, allow

        expected_python_type = type_map[expected_type]
        return isinstance(value, expected_python_type)

    def to_schema(self) -> Dict[str, Any]:
        """Convert tool to JSON schema format.

        Returns:
            Tool schema as dict
        """
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": self.parameters.type,
                "properties": self.parameters.properties,
                "required": self.parameters.required,
            },
        }
