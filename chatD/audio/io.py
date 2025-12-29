"""Audio I/O interfaces and implementations."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Optional

import numpy as np

from ..infrastructure import get_logger
from .frame import AudioFrame

logger = get_logger(__name__)


class AudioIOError(Exception):
    """Audio I/O error."""


class IAudioInput(ABC):
    """Audio input interface."""

    @abstractmethod
    def start(self) -> None:
        """Start audio input."""
        pass

    @abstractmethod
    def stop(self) -> None:
        """Stop audio input."""
        pass

    @abstractmethod
    def read(self) -> Optional[AudioFrame]:
        """Read audio frame.

        Returns:
            Audio frame if available, None otherwise
        """
        pass

    @abstractmethod
    def is_active(self) -> bool:
        """Check if input is active.

        Returns:
            True if active
        """
        pass


class IAudioOutput(ABC):
    """Audio output interface."""

    @abstractmethod
    def play(self, audio: AudioFrame) -> None:
        """Play audio frame synchronously.

        Args:
            audio: Audio frame to play
        """
        pass

    @abstractmethod
    async def play_async(self, audio: AudioFrame) -> None:
        """Play audio frame asynchronously.

        Args:
            audio: Audio frame to play
        """
        pass

    @abstractmethod
    def stop(self) -> None:
        """Stop playback."""
        pass

    @abstractmethod
    def is_playing(self) -> bool:
        """Check if playing.

        Returns:
            True if playing
        """
        pass


class MockAudioInput(IAudioInput):
    """Mock audio input for testing."""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        chunk_size: int = 1024,
    ):
        """Initialize mock audio input.

        Args:
            sample_rate: Sample rate in Hz
            channels: Number of channels
            chunk_size: Chunk size in samples
        """
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size
        self._active = False
        self._queue: asyncio.Queue[AudioFrame] = asyncio.Queue()

    def start(self) -> None:
        """Start audio input."""
        self._active = True
        logger.info("Mock audio input started")

    def stop(self) -> None:
        """Stop audio input."""
        self._active = False
        logger.info("Mock audio input stopped")

    def read(self) -> Optional[AudioFrame]:
        """Read audio frame.

        Returns:
            Mock audio frame with silence
        """
        if not self._active:
            return None

        # Generate silent audio
        samples = np.zeros(self.chunk_size * self.channels, dtype=np.int16)
        data = samples.tobytes()

        return AudioFrame.from_bytes(
            data=data,
            sample_rate=self.sample_rate,
            channels=self.channels,
            sample_width=2,
        )

    def is_active(self) -> bool:
        """Check if input is active."""
        return self._active

    def feed(self, frame: AudioFrame) -> None:
        """Feed audio frame for testing.

        Args:
            frame: Audio frame to feed
        """
        self._queue.put_nowait(frame)


class MockAudioOutput(IAudioOutput):
    """Mock audio output for testing."""

    def __init__(self):
        """Initialize mock audio output."""
        self._playing = False
        self._played_frames: list[AudioFrame] = []

    def play(self, audio: AudioFrame) -> None:
        """Play audio frame synchronously.

        Args:
            audio: Audio frame to play
        """
        self._played_frames.append(audio)
        logger.debug(f"Mock audio output played {audio.duration_ms:.1f}ms")

    async def play_async(self, audio: AudioFrame) -> None:
        """Play audio frame asynchronously.

        Args:
            audio: Audio frame to play
        """
        self._playing = True
        self._played_frames.append(audio)
        # Simulate playback delay
        await asyncio.sleep(audio.duration_ms / 1000)
        self._playing = False
        logger.debug(f"Mock audio output played {audio.duration_ms:.1f}ms")

    def stop(self) -> None:
        """Stop playback."""
        self._playing = False
        logger.info("Mock audio output stopped")

    def is_playing(self) -> bool:
        """Check if playing."""
        return self._playing

    def get_played_frames(self) -> list[AudioFrame]:
        """Get list of played frames (for testing).

        Returns:
            List of played frames
        """
        return self._played_frames

    def clear(self) -> None:
        """Clear played frames."""
        self._played_frames = []
