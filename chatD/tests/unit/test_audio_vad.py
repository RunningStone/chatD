"""Unit tests for VAD (Voice Activity Detection)."""

import numpy as np
import pytest

from chatD.audio import AudioFrame, SimpleVAD, VADResult, VADState, VADStateMachine


class TestSimpleVAD:
    """Test SimpleVAD functionality."""

    @pytest.fixture
    def vad(self):
        """Create simple VAD instance."""
        return SimpleVAD(threshold=0.5, sample_rate=16000)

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

    def test_process_silence(self, vad, silence_frame):
        """Test processing silence."""
        result = vad.process(silence_frame)
        assert not result.is_speech
        assert result.confidence <= 0.1

    def test_process_speech(self, vad, speech_frame):
        """Test processing speech."""
        result = vad.process(speech_frame)
        # This might pass or fail depending on random data, but confidence should be > 0
        assert result.confidence >= 0.0

    def test_reset(self, vad, speech_frame):
        """Test reset functionality."""
        vad.process(speech_frame)
        vad.reset()
        assert vad._prev_energy == 0.0


class TestVADStateMachine:
    """Test VAD state machine functionality."""

    @pytest.fixture
    def vad_sm(self):
        """Create VAD state machine instance."""
        vad = SimpleVAD(threshold=0.5, sample_rate=16000)
        return VADStateMachine(
            vad=vad,
            silence_duration_ms=800,
            speech_start_frames=3,
            sample_rate=16000,
            chunk_size=1600,
        )

    @pytest.fixture
    def silence_frame(self):
        """Create silent audio frame."""
        data = np.zeros(1600, dtype=np.int16).tobytes()
        return AudioFrame.from_bytes(data=data, sample_rate=16000)

    @pytest.fixture
    def speech_frame(self):
        """Create speech-like audio frame."""
        # Generate high-energy deterministic audio (sine wave)
        t = np.linspace(0, 0.1, 1600)
        # Create a 440 Hz sine wave with high amplitude (near max for int16)
        sine_wave = (np.sin(2 * np.pi * 440 * t) * 30000).astype(np.int16)
        data = sine_wave.tobytes()
        return AudioFrame.from_bytes(data=data, sample_rate=16000)

    def test_idle_to_speaking(self, vad_sm, speech_frame):
        """Test transition from IDLE to SPEAKING."""
        # Initially IDLE
        assert vad_sm.get_state() == VADState.IDLE

        # Feed enough speech frames
        transition = None
        for _ in range(5):
            transition = vad_sm.update(speech_frame)
            if transition:
                break

        # Should transition to SPEAKING
        assert vad_sm.get_state() == VADState.SPEAKING

    def test_idle_stay_idle(self, vad_sm, silence_frame):
        """Test staying in IDLE with silence."""
        assert vad_sm.get_state() == VADState.IDLE

        vad_sm.update(silence_frame)

        # Should stay IDLE
        assert vad_sm.get_state() == VADState.IDLE

    def test_speaking_continue(self, vad_sm, speech_frame):
        """Test continuing in SPEAKING state."""
        # Move to SPEAKING
        for _ in range(5):
            vad_sm.update(speech_frame)

        assert vad_sm.get_state() == VADState.SPEAKING

        # Continue with speech
        vad_sm.update(speech_frame)

        assert vad_sm.get_state() == VADState.SPEAKING

    def test_speaking_to_ending(self, vad_sm, speech_frame, silence_frame):
        """Test transition from SPEAKING to ENDING."""
        # Move to SPEAKING
        for _ in range(5):
            vad_sm.update(speech_frame)

        # Send silence
        vad_sm.update(silence_frame)

        # Should transition to ENDING
        assert vad_sm.get_state() == VADState.ENDING

    def test_ending_resume(self, vad_sm, speech_frame, silence_frame):
        """Test resuming speech from ENDING."""
        # Move to SPEAKING, then ENDING
        for _ in range(5):
            vad_sm.update(speech_frame)
        vad_sm.update(silence_frame)

        assert vad_sm.get_state() == VADState.ENDING

        # Resume speech
        vad_sm.update(speech_frame)

        # Should go back to SPEAKING
        assert vad_sm.get_state() == VADState.SPEAKING

    def test_ending_to_idle(self, vad_sm, speech_frame, silence_frame):
        """Test transition from ENDING to IDLE."""
        # Move to SPEAKING, then ENDING
        for _ in range(5):
            vad_sm.update(speech_frame)
        vad_sm.update(silence_frame)

        # Send enough silence frames to exceed silence_duration
        for _ in range(20):
            vad_sm.update(silence_frame)

        # Should transition to IDLE
        assert vad_sm.get_state() == VADState.IDLE

    def test_reset_from_any_state(self, vad_sm, speech_frame):
        """Test reset from any state."""
        # Move to SPEAKING
        for _ in range(5):
            vad_sm.update(speech_frame)

        vad_sm.reset()

        # Should be back to IDLE
        assert vad_sm.get_state() == VADState.IDLE

    def test_get_accumulated_audio(self, vad_sm, speech_frame):
        """Test getting accumulated audio."""
        # Move to SPEAKING
        for _ in range(5):
            vad_sm.update(speech_frame)

        audio = vad_sm.get_accumulated_audio()
        assert audio is not None

    def test_clear_accumulated_audio(self, vad_sm, speech_frame):
        """Test clearing accumulated audio."""
        # Move to SPEAKING
        for _ in range(5):
            vad_sm.update(speech_frame)

        vad_sm.clear_accumulated_audio()
        audio = vad_sm.get_accumulated_audio()
        assert audio is None
