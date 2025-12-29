"""Unit tests for AudioFrame."""

import numpy as np
import pytest

from chatD.audio import AudioFrame, AudioFrameError


class TestAudioFrame:
    """Test AudioFrame."""

    def test_create_valid_frame(self):
        """Test creating valid audio frame."""
        # 100ms of 16kHz mono audio
        samples = 1600
        data = np.zeros(samples, dtype=np.int16).tobytes()

        frame = AudioFrame.from_bytes(
            data=data,
            sample_rate=16000,
            channels=1,
            sample_width=2,
        )

        assert frame.sample_rate == 16000
        assert frame.channels == 1
        assert frame.sample_width == 2
        assert len(frame) == samples

    def test_create_empty_data(self):
        """Test creating frame with empty data."""
        with pytest.raises(AudioFrameError, match="Empty audio data"):
            AudioFrame.from_bytes(
                data=b"",
                sample_rate=16000,
                channels=1,
                sample_width=2,
            )

    def test_data_length_mismatch(self):
        """Test data length mismatch."""
        # Create data that doesn't match duration
        data = b"\x00" * 1000

        with pytest.raises(AudioFrameError, match="Data length mismatch"):
            AudioFrame(
                data=data,
                sample_rate=16000,
                channels=1,
                sample_width=2,
                timestamp=0.0,
                duration_ms=100.0,  # Would require 3200 bytes
            )

    def test_to_numpy_mono(self):
        """Test converting mono audio to numpy."""
        samples = 1600
        data = np.arange(samples, dtype=np.int16).tobytes()

        frame = AudioFrame.from_bytes(
            data=data,
            sample_rate=16000,
            channels=1,
            sample_width=2,
        )

        arr = frame.to_numpy()
        assert arr.shape == (samples,)
        assert arr.dtype == np.int16

    def test_to_numpy_stereo(self):
        """Test converting stereo audio to numpy."""
        samples = 1600
        data = np.arange(samples * 2, dtype=np.int16).tobytes()

        frame = AudioFrame.from_bytes(
            data=data,
            sample_rate=16000,
            channels=2,
            sample_width=2,
        )

        arr = frame.to_numpy()
        assert arr.shape == (samples, 2)

    def test_normalize_silence(self):
        """Test normalizing silent audio."""
        # All zeros
        samples = 1600
        data = np.zeros(samples, dtype=np.int16).tobytes()

        frame = AudioFrame.from_bytes(data=data)
        normalized = frame.normalize()

        # Should return unchanged for silence
        assert normalized.data == frame.data

    def test_concat_same_format(self):
        """Test concatenating frames with same format."""
        samples = 800
        data1 = np.zeros(samples, dtype=np.int16).tobytes()
        data2 = np.ones(samples, dtype=np.int16).tobytes()

        frame1 = AudioFrame.from_bytes(data=data1)
        frame2 = AudioFrame.from_bytes(data=data2)

        combined = frame1.concat(frame2)

        assert len(combined) == samples * 2
        assert combined.sample_rate == frame1.sample_rate

    def test_concat_different_rate(self):
        """Test concatenating frames with different sample rates."""
        frame1 = AudioFrame.from_bytes(
            data=np.zeros(800, dtype=np.int16).tobytes(),
            sample_rate=16000,
        )
        frame2 = AudioFrame.from_bytes(
            data=np.zeros(800, dtype=np.int16).tobytes(),
            sample_rate=48000,
        )

        with pytest.raises(AudioFrameError, match="Sample rate mismatch"):
            frame1.concat(frame2)


@pytest.mark.parametrize("sample_rate", [8000, 16000, 22050, 44100, 48000])
def test_valid_sample_rates(sample_rate: int):
    """Test all valid sample rates."""
    samples = int(sample_rate * 0.1)  # 100ms
    data = np.zeros(samples, dtype=np.int16).tobytes()

    frame = AudioFrame.from_bytes(
        data=data,
        sample_rate=sample_rate,
    )

    assert frame.sample_rate == sample_rate


def test_invalid_sample_rate():
    """Test invalid sample rate."""
    data = np.zeros(1000, dtype=np.int16).tobytes()

    with pytest.raises(AudioFrameError, match="Invalid sample_rate"):
        AudioFrame.from_bytes(
            data=data,
            sample_rate=12000,  # Not in valid set
        )
