"""Unit tests for VAD (Voice Activity Detection)."""

import numpy as np
import pytest

from chatD.audio import AudioFrame, VAD, VADResult, VADState


class TestVAD:
    """Test VAD functionality."""

    @pytest.fixture
    def vad(self):
        """Create VAD instance."""
        return VAD(threshold=0.5, sample_rate=16000)

    @pytest.fixture
    def silence_frame(self):
        """Create silent audio frame."""
        data = np.zeros(1600, dtype=np.int16).tobytes()
        return AudioFrame.from_bytes(data=data, sample_rate=16000)

    @pytest.fixture
    def speech_frame(self):
        """Create speech-like audio frame."""
        # Generate some non-zero audio
        data = (np.random.rand(1600) * 1000).astype(np.int16).tobytes()
        return AudioFrame.from_bytes(data=data, sample_rate=16000)

    def test_idle_to_speaking(self, vad, speech_frame):
        """Test transition from IDLE to SPEAKING."""
        # Initially IDLE
        assert vad.state == VADState.IDLE

        # Feed enough speech frames
        for _ in range(5):  # Trigger requires multiple frames
            result = vad.process(speech_frame)

        # Should transition to SPEAKING
        assert vad.state == VADState.SPEAKING

    def test_idle_stay_idle(self, vad, silence_frame):
        """Test staying in IDLE with silence."""
        assert vad.state == VADState.IDLE

        result = vad.process(silence_frame)

        # Should stay IDLE
        assert vad.state == VADState.IDLE
        assert not result.is_speech

    def test_speaking_continue(self, vad, speech_frame):
        """Test continuing in SPEAKING state."""
        # Move to SPEAKING
        for _ in range(5):
            vad.process(speech_frame)

        assert vad.state == VADState.SPEAKING

        # Continue with speech
        result = vad.process(speech_frame)

        assert vad.state == VADState.SPEAKING
        assert result.is_speech

    def test_speaking_to_ending(self, vad, speech_frame, silence_frame):
        """Test transition from SPEAKING to ENDING."""
        # Move to SPEAKING
        for _ in range(5):
            vad.process(speech_frame)

        # Send silence
        result = vad.process(silence_frame)

        # Should transition to ENDING
        assert vad.state == VADState.ENDING

    def test_ending_resume(self, vad, speech_frame, silence_frame):
        """Test resuming speech from ENDING."""
        # Move to SPEAKING, then ENDING
        for _ in range(5):
            vad.process(speech_frame)
        vad.process(silence_frame)

        assert vad.state == VADState.ENDING

        # Resume speech
        result = vad.process(speech_frame)

        # Should go back to SPEAKING
        assert vad.state == VADState.SPEAKING

    def test_ending_to_idle(self, vad, speech_frame, silence_frame):
        """Test transition from ENDING to IDLE."""
        # Move to SPEAKING, then ENDING
        for _ in range(5):
            vad.process(speech_frame)
        vad.process(silence_frame)

        # Send enough silence frames to exceed silence_duration
        for _ in range(20):  # Enough to trigger timeout
            vad.process(silence_frame)

        # Should transition to IDLE
        assert vad.state == VADState.IDLE

    def test_reset_from_any_state(self, vad, speech_frame):
        """Test reset from any state."""
        # Move to SPEAKING
        for _ in range(5):
            vad.process(speech_frame)

        vad.reset()

        # Should be back to IDLE
        assert vad.state == VADState.IDLE

    def test_confidence_zero(self, vad):
        """Test with zero confidence (silence)."""
        # Very low energy frame
        data = np.zeros(1600, dtype=np.int16).tobytes()
        frame = AudioFrame.from_bytes(data=data, sample_rate=16000)

        result = vad.process(frame)

        assert result.confidence <= 0.1  # Very low
        assert not result.is_speech

    def test_confidence_high(self, vad):
        """Test with high confidence (loud speech)."""
        # High energy frame
        data = (np.random.rand(1600) * 5000).astype(np.int16).tobytes()
        frame = AudioFrame.from_bytes(data=data, sample_rate=16000)

        result = vad.process(frame)

        assert result.confidence > 0.5  # Should be confident
        assert result.is_speech
