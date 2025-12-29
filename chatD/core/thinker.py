"""Thinker module for model inference."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncIterator, Dict, Any

from ..infrastructure import ModelConfig, get_logger
from .types import ThinkRequest, ThinkResponse, TokenUsage

logger = get_logger(__name__)


class ThinkerError(Exception):
    """Thinker error."""


class TimeoutError(ThinkerError):
    """Timeout error."""


@dataclass
class Capabilities:
    """Model capabilities."""

    supports_audio_input: bool = False
    supports_audio_output: bool = False
    supports_tool_calling: bool = False
    max_context_length: int = 0


class IThinker(ABC):
    """Thinker interface."""

    @abstractmethod
    async def think(self, request: ThinkRequest) -> ThinkResponse:
        """Perform inference.

        Args:
            request: Think request

        Returns:
            Think response

        Raises:
            ThinkerError: If inference fails
            TimeoutError: If inference times out
        """
        pass

    @abstractmethod
    async def think_stream(self, request: ThinkRequest) -> AsyncIterator[str]:
        """Perform streaming inference.

        Args:
            request: Think request

        Yields:
            Text chunks

        Raises:
            ThinkerError: If inference fails
        """
        pass

    @abstractmethod
    def get_capabilities(self) -> Capabilities:
        """Get model capabilities.

        Returns:
            Capabilities
        """
        pass


class MockThinker(IThinker):
    """Mock thinker for testing."""

    def __init__(self, config: ModelConfig):
        """Initialize mock thinker.

        Args:
            config: Model configuration
        """
        self.config = config
        self._call_count = 0
        self._configured_response: Optional[str] = None
        self._configured_latency: float = 0.1

    async def think(self, request: ThinkRequest) -> ThinkResponse:
        """Perform mock inference."""
        start_time = time.time()
        self._call_count += 1

        # Simulate latency
        await asyncio.sleep(self._configured_latency)

        # Generate response
        if self._configured_response:
            text = self._configured_response
        else:
            text = f"Mock response to: {request.messages[-1].content if request.messages else 'empty'}"

        latency_ms = (time.time() - start_time) * 1000

        return ThinkResponse(
            text=text,
            audio=None,  # Mock doesn't generate audio
            usage=TokenUsage(
                prompt_tokens=len(text.split()) * 2,
                completion_tokens=len(text.split()),
                total_tokens=len(text.split()) * 3,
            ),
            latency_ms=latency_ms,
            finish_reason="stop",
        )

    async def think_stream(self, request: ThinkRequest) -> AsyncIterator[str]:
        """Perform mock streaming inference."""
        text = self._configured_response or "Mock streaming response"
        words = text.split()

        for word in words:
            await asyncio.sleep(0.05)  # Simulate streaming delay
            yield word + " "

    def get_capabilities(self) -> Capabilities:
        """Get mock capabilities."""
        return Capabilities(
            supports_audio_input=False,
            supports_audio_output=False,
            supports_tool_calling=False,
            max_context_length=self.config.context_limit,
        )

    def configure_response(self, text: str) -> None:
        """Configure mock response.

        Args:
            text: Response text
        """
        self._configured_response = text

    def configure_latency(self, latency_ms: float) -> None:
        """Configure mock latency.

        Args:
            latency_ms: Latency in milliseconds
        """
        self._configured_latency = latency_ms / 1000

    def get_call_count(self) -> int:
        """Get number of calls."""
        return self._call_count


# Import asyncio and dataclass for the implementations above
import asyncio
from dataclasses import dataclass
from typing import Optional
