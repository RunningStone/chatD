"""Voice Activity Detection (VAD) module."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Optional

import numpy as np
import torch

from ..infrastructure import get_logger
from .frame import AudioFrame

logger = get_logger(__name__)


class VADState(Enum):
    """VAD state machine states."""

    IDLE = "idle"  # Not speaking
    SPEAKING = "speaking"  # Currently speaking
    ENDING = "ending"  # Speech ending (silence detected)


@dataclass
class VADResult:
    """VAD result."""

    is_speech: bool
    confidence: float
    speech_start: Optional[float] = None
    speech_end: Optional[float] = None


@dataclass
class StateTransition:
    """State transition information."""

    from_state: VADState
    to_state: VADState
    timestamp: float


class IVAD(ABC):
    """VAD interface."""

    @abstractmethod
    def process(self, frame: AudioFrame) -> VADResult:
        """Process audio frame.

        Args:
            frame: Audio frame to process

        Returns:
            VAD result
        """
        pass

    @abstractmethod
    def reset(self) -> None:
        """Reset VAD state."""
        pass


class SimpleVAD(IVAD):
    """Simple energy-based VAD.

    This is a basic implementation for testing. In production, use Silero VAD or WebRTC VAD.
    """

    def __init__(self, threshold: float = 0.5, sample_rate: int = 16000):
        """Initialize simple VAD.

        Args:
            threshold: Energy threshold (0-1)
            sample_rate: Sample rate in Hz
        """
        self.threshold = threshold
        self.sample_rate = sample_rate
        self._prev_energy = 0.0

    def process(self, frame: AudioFrame) -> VADResult:
        """Process audio frame using energy-based detection.

        Args:
            frame: Audio frame to process

        Returns:
            VAD result
        """
        # Convert to numpy array
        arr = frame.to_numpy()

        # Calculate RMS energy
        rms = np.sqrt(np.mean(arr.astype(np.float32) ** 2))

        # Normalize to 0-1 range
        if frame.sample_width == 1:
            max_val = 128.0
        elif frame.sample_width == 2:
            max_val = 32768.0
        else:  # 4 bytes
            max_val = 2147483648.0

        energy = rms / max_val

        # Determine if speech
        is_speech = energy > self.threshold
        confidence = min(energy / self.threshold, 1.0) if self.threshold > 0 else 0.0

        # Update previous energy for smoothing
        self._prev_energy = 0.9 * self._prev_energy + 0.1 * energy

        return VADResult(
            is_speech=is_speech,
            confidence=confidence,
        )

    def reset(self) -> None:
        """Reset VAD state."""
        self._prev_energy = 0.0


class VADStateMachine:
    """VAD state machine for managing speech detection states."""

    def __init__(
        self,
        vad: IVAD,
        silence_duration_ms: float = 800.0,
        speech_start_frames: int = 3,
        sample_rate: int = 16000,
        chunk_size: int = 1024,
    ):
        """Initialize VAD state machine.

        Args:
            vad: VAD implementation
            silence_duration_ms: Silence duration threshold in milliseconds
            speech_start_frames: Number of consecutive speech frames to start
            sample_rate: Sample rate in Hz
            chunk_size: Chunk size in samples
        """
        self.vad = vad
        self.silence_duration_ms = silence_duration_ms
        self.speech_start_frames = speech_start_frames
        self.sample_rate = sample_rate
        self.chunk_size = chunk_size

        # State
        self._state = VADState.IDLE
        self._speech_frames = 0
        self._silence_frames = 0
        self._accumulated_audio: list[AudioFrame] = []
        self._last_transition_time = 0.0

        # Calculate frame duration
        self._frame_duration_ms = (chunk_size / sample_rate) * 1000

        # Calculate silence threshold in frames
        self._silence_threshold_frames = int(silence_duration_ms / self._frame_duration_ms)

    def update(self, frame: AudioFrame) -> Optional[StateTransition]:
        """Update state machine with new audio frame.

        Args:
            frame: Audio frame to process

        Returns:
            State transition if state changed, None otherwise
        """
        # Process frame through VAD
        result = self.vad.process(frame)

        # Handle low confidence as uncertain
        if 0.3 <= result.confidence < 0.5:
            # Keep current state for uncertain results
            return None

        old_state = self._state
        transition = None

        if self._state == VADState.IDLE:
            if result.is_speech:
                self._speech_frames += 1
                if self._speech_frames >= self.speech_start_frames:
                    # Transition to SPEAKING
                    self._state = VADState.SPEAKING
                    self._silence_frames = 0
                    self._accumulated_audio = [frame]
                    transition = StateTransition(
                        from_state=old_state,
                        to_state=self._state,
                        timestamp=frame.timestamp,
                    )
                    logger.debug(f"Speech started at {frame.timestamp:.2f}")
            else:
                self._speech_frames = 0

        elif self._state == VADState.SPEAKING:
            if result.is_speech:
                # Continue speaking
                self._accumulated_audio.append(frame)
                self._silence_frames = 0
            else:
                # Start silence detection
                self._state = VADState.ENDING
                self._silence_frames = 1
                self._accumulated_audio.append(frame)
                transition = StateTransition(
                    from_state=old_state,
                    to_state=self._state,
                    timestamp=frame.timestamp,
                )

        elif self._state == VADState.ENDING:
            self._accumulated_audio.append(frame)

            if result.is_speech:
                # Resume speaking
                self._state = VADState.SPEAKING
                self._silence_frames = 0
                transition = StateTransition(
                    from_state=old_state,
                    to_state=self._state,
                    timestamp=frame.timestamp,
                )
            else:
                self._silence_frames += 1

                if self._silence_frames >= self._silence_threshold_frames:
                    # End of speech
                    self._state = VADState.IDLE
                    self._speech_frames = 0
                    self._silence_frames = 0
                    transition = StateTransition(
                        from_state=old_state,
                        to_state=self._state,
                        timestamp=frame.timestamp,
                    )
                    logger.debug(f"Speech ended at {frame.timestamp:.2f}")

        return transition

    def get_state(self) -> VADState:
        """Get current state.

        Returns:
            Current VAD state
        """
        return self._state

    def get_accumulated_audio(self) -> Optional[AudioFrame]:
        """Get accumulated audio frames.

        Returns:
            Concatenated audio frame if available, None otherwise
        """
        if not self._accumulated_audio:
            return None

        # Concatenate all frames
        result = self._accumulated_audio[0]
        for frame in self._accumulated_audio[1:]:
            result = result.concat(frame)

        return result

    def clear_accumulated_audio(self) -> None:
        """Clear accumulated audio."""
        self._accumulated_audio = []

    def reset(self) -> None:
        """Reset state machine."""
        self._state = VADState.IDLE
        self._speech_frames = 0
        self._silence_frames = 0
        self._accumulated_audio = []
        self.vad.reset()
        logger.debug("VAD state machine reset")

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"VADStateMachine("
            f"state={self._state.value}, "
            f"speech_frames={self._speech_frames}, "
            f"silence_frames={self._silence_frames}, "
            f"accumulated={len(self._accumulated_audio)}"
            f")"
        )
