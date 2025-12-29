"""Audio layer - audio processing components."""

from .frame import AudioFrame, AudioFrameError
from .io import (
    AudioIOError,
    IAudioInput,
    IAudioOutput,
    MockAudioInput,
    MockAudioOutput,
)
from .vad import (
    IVAD,
    SimpleVAD,
    StateTransition,
    VADResult,
    VADState,
    VADStateMachine,
)

__all__ = [
    # Frame
    "AudioFrame",
    "AudioFrameError",
    # I/O
    "IAudioInput",
    "IAudioOutput",
    "AudioIOError",
    "MockAudioInput",
    "MockAudioOutput",
    # VAD
    "IVAD",
    "SimpleVAD",
    "VADResult",
    "VADState",
    "StateTransition",
    "VADStateMachine",
]
