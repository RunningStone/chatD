"""Memory layer data types."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Literal, Optional

from ..core.types import Message


@dataclass
class Turn:
    """A conversation turn (user + assistant pair)."""

    id: str
    session_id: str
    timestamp: datetime
    role: Literal["user", "assistant"]
    text: str
    audio_path: Optional[Path] = None
    token_count: int = 0
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "session_id": self.session_id,
            "timestamp": self.timestamp.isoformat(),
            "role": self.role,
            "text": self.text,
            "audio_path": str(self.audio_path) if self.audio_path else None,
            "token_count": self.token_count,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Turn:
        """Create from dictionary."""
        return cls(
            id=data["id"],
            session_id=data["session_id"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            role=data["role"],
            text=data["text"],
            audio_path=Path(data["audio_path"]) if data.get("audio_path") else None,
            token_count=data.get("token_count", 0),
            metadata=data.get("metadata", {}),
        )


@dataclass
class ContextResult:
    """Result of building context."""

    messages: List[Message]
    retrieved_turns: List[Turn] = field(default_factory=list)
    recent_turns: List[Turn] = field(default_factory=list)
    total_tokens: int = 0


@dataclass
class CompressResult:
    """Result of compression."""

    summary: Optional[str] = None
    kept_turns: List[Turn] = field(default_factory=list)
    removed_count: int = 0
    original_tokens: int = 0
    compressed_tokens: int = 0
