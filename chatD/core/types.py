"""Core data types and structures."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from ..audio import AudioFrame


class MessageRole(Enum):
    """Message role."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


@dataclass
class Message:
    """Chat message."""

    role: MessageRole
    content: str
    audio: Optional[AudioFrame] = None
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "role": self.role.value,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class TokenUsage:
    """Token usage statistics."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


@dataclass
class ToolCall:
    """Tool call information."""

    tool_name: str
    parameters: Dict[str, Any]
    call_id: str


@dataclass
class ThinkRequest:
    """Request for thinking/inference."""

    messages: List[Message]
    audio_input: Optional[AudioFrame] = None
    max_tokens: int = 1024
    temperature: float = 0.7
    output_audio: bool = True
    tools: Optional[List[Dict[str, Any]]] = None


@dataclass
class ThinkResponse:
    """Response from thinking/inference."""

    text: str
    audio: Optional[AudioFrame] = None
    tool_calls: Optional[List[ToolCall]] = None
    usage: TokenUsage = field(default_factory=lambda: TokenUsage(0, 0, 0))
    latency_ms: float = 0.0
    finish_reason: str = "stop"


class RouteTarget(Enum):
    """Route target."""

    LOCAL = "local"  # Local Qwen3-Omni
    CLAUDE_API = "claude_api"  # Claude API (Q&A)
    CLAUDE_CODE = "claude_code"  # Claude-Code (code tasks)


@dataclass
class RouteRequest:
    """Request for routing decision."""

    messages: List[Message]
    context_summary: str = ""


@dataclass
class RouteDecision:
    """Routing decision."""

    target: RouteTarget
    confidence: float
    reason: str
    estimated_cost: float = 0.0


@dataclass
class ConfidenceScore:
    """Confidence score from estimator."""

    score: float
    method: str
    details: Dict[str, Any] = field(default_factory=dict)


class OrchestratorState(Enum):
    """Orchestrator state."""

    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    RESPONDING = "responding"
    PAUSED = "paused"
    ERROR = "error"
