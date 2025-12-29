"""Audio frame data structure."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Literal

import numpy as np
import torch
import torchaudio


class AudioFrameError(Exception):
    """Audio frame error."""


@dataclass
class AudioFrame:
    """Audio frame data structure.

    Attributes:
        data: PCM audio data (bytes)
        sample_rate: Sample rate in Hz
        channels: Number of channels
        sample_width: Sample width in bytes (1=8-bit, 2=16-bit, 4=32-bit)
        timestamp: Timestamp when frame was captured
        duration_ms: Duration in milliseconds
    """

    data: bytes
    sample_rate: int
    channels: int
    sample_width: int
    timestamp: float
    duration_ms: float

    def __post_init__(self) -> None:
        """Validate audio frame data."""
        # Validate sample rate
        valid_rates = {8000, 16000, 22050, 44100, 48000}
        if self.sample_rate not in valid_rates:
            raise AudioFrameError(
                f"Invalid sample_rate: {self.sample_rate}, must be one of {valid_rates}"
            )

        # Validate channels
        if self.channels not in {1, 2}:
            raise AudioFrameError(f"Invalid channels: {self.channels}, must be 1 or 2")

        # Validate sample width
        if self.sample_width not in {1, 2, 4}:
            raise AudioFrameError(
                f"Invalid sample_width: {self.sample_width}, must be 1, 2, or 4"
            )

        # Validate duration
        if self.duration_ms <= 0:
            raise AudioFrameError(f"Invalid duration_ms: {self.duration_ms}, must be > 0")

        # Validate data length
        expected_len = int(self.sample_rate * self.channels * self.sample_width * (self.duration_ms / 1000))
        if len(self.data) != expected_len:
            raise AudioFrameError(
                f"Data length mismatch: expected {expected_len} bytes, got {len(self.data)} bytes"
            )

    @classmethod
    def from_bytes(
        cls,
        data: bytes,
        sample_rate: int = 16000,
        channels: int = 1,
        sample_width: int = 2,
    ) -> "AudioFrame":
        """Create AudioFrame from raw bytes.

        Args:
            data: PCM audio data
            sample_rate: Sample rate in Hz
            channels: Number of channels
            sample_width: Sample width in bytes

        Returns:
            AudioFrame instance
        """
        if len(data) == 0:
            raise AudioFrameError("Empty audio data")

        duration_ms = (len(data) / (sample_rate * channels * sample_width)) * 1000
        timestamp = time.time()

        return cls(
            data=data,
            sample_rate=sample_rate,
            channels=channels,
            sample_width=sample_width,
            timestamp=timestamp,
            duration_ms=duration_ms,
        )

    def to_numpy(self) -> np.ndarray:
        """Convert to NumPy array.

        Returns:
            NumPy array with shape (samples,) for mono or (samples, channels) for stereo
        """
        # Determine dtype based on sample width
        dtype_map = {
            1: np.uint8,
            2: np.int16,
            4: np.int32,
        }
        dtype = dtype_map[self.sample_width]

        # Convert bytes to numpy array
        arr = np.frombuffer(self.data, dtype=dtype)

        # Reshape for stereo
        if self.channels == 2:
            arr = arr.reshape(-1, 2)

        return arr

    def to_tensor(self) -> torch.Tensor:
        """Convert to PyTorch tensor.

        Returns:
            PyTorch tensor with shape (channels, samples), normalized to [-1, 1]
        """
        arr = self.to_numpy()

        # Convert to float and normalize
        if self.sample_width == 1:
            # uint8: [0, 255] -> [-1, 1]
            arr = (arr.astype(np.float32) - 128) / 128
        elif self.sample_width == 2:
            # int16: [-32768, 32767] -> [-1, 1]
            arr = arr.astype(np.float32) / 32768
        elif self.sample_width == 4:
            # int32: [-2147483648, 2147483647] -> [-1, 1]
            arr = arr.astype(np.float32) / 2147483648

        # Convert to tensor and reshape to (channels, samples)
        tensor = torch.from_numpy(arr)
        if self.channels == 1:
            tensor = tensor.unsqueeze(0)  # (samples,) -> (1, samples)
        else:
            tensor = tensor.transpose(0, 1)  # (samples, 2) -> (2, samples)

        return tensor

    def resample(self, target_rate: int) -> "AudioFrame":
        """Resample audio to target sample rate.

        Args:
            target_rate: Target sample rate

        Returns:
            Resampled AudioFrame
        """
        if target_rate == self.sample_rate:
            return self

        # Convert to tensor
        waveform = self.to_tensor()

        # Resample
        resampled = torchaudio.functional.resample(
            waveform,
            orig_freq=self.sample_rate,
            new_freq=target_rate,
        )

        # Convert back to bytes
        if self.sample_width == 2:
            arr = (resampled.numpy() * 32768).astype(np.int16)
        elif self.sample_width == 4:
            arr = (resampled.numpy() * 2147483648).astype(np.int32)
        else:  # sample_width == 1
            arr = ((resampled.numpy() * 128) + 128).astype(np.uint8)

        # Reshape for channels
        if self.channels == 2:
            arr = arr.transpose(1, 0)

        data = arr.tobytes()
        duration_ms = (len(data) / (target_rate * self.channels * self.sample_width)) * 1000

        return AudioFrame(
            data=data,
            sample_rate=target_rate,
            channels=self.channels,
            sample_width=self.sample_width,
            timestamp=self.timestamp,
            duration_ms=duration_ms,
        )

    def normalize(self) -> "AudioFrame":
        """Normalize audio to [-1, 1] range.

        Returns:
            Normalized AudioFrame
        """
        arr = self.to_numpy()

        # Check if all zeros (silence)
        if np.all(arr == 0):
            return self

        # Normalize
        max_val = np.abs(arr).max()
        if max_val > 0:
            arr = arr / max_val

            # Scale back to original dtype range
            if self.sample_width == 1:
                arr = ((arr * 127) + 128).astype(np.uint8)
            elif self.sample_width == 2:
                arr = (arr * 32767).astype(np.int16)
            elif self.sample_width == 4:
                arr = (arr * 2147483647).astype(np.int32)

        data = arr.tobytes()

        return AudioFrame(
            data=data,
            sample_rate=self.sample_rate,
            channels=self.channels,
            sample_width=self.sample_width,
            timestamp=self.timestamp,
            duration_ms=self.duration_ms,
        )

    def concat(self, other: "AudioFrame") -> "AudioFrame":
        """Concatenate with another AudioFrame.

        Args:
            other: Another AudioFrame

        Returns:
            Concatenated AudioFrame

        Raises:
            AudioFrameError: If frames have incompatible formats
        """
        # Check compatibility
        if self.sample_rate != other.sample_rate:
            raise AudioFrameError(
                f"Sample rate mismatch: {self.sample_rate} != {other.sample_rate}"
            )
        if self.channels != other.channels:
            raise AudioFrameError(f"Channel mismatch: {self.channels} != {other.channels}")
        if self.sample_width != other.sample_width:
            raise AudioFrameError(
                f"Sample width mismatch: {self.sample_width} != {other.sample_width}"
            )

        # Concatenate data
        data = self.data + other.data
        duration_ms = self.duration_ms + other.duration_ms

        return AudioFrame(
            data=data,
            sample_rate=self.sample_rate,
            channels=self.channels,
            sample_width=self.sample_width,
            timestamp=self.timestamp,  # Keep original timestamp
            duration_ms=duration_ms,
        )

    def __len__(self) -> int:
        """Return number of samples."""
        return len(self.data) // (self.channels * self.sample_width)

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"AudioFrame("
            f"duration={self.duration_ms:.1f}ms, "
            f"rate={self.sample_rate}Hz, "
            f"channels={self.channels}, "
            f"width={self.sample_width}B, "
            f"samples={len(self)}"
            f")"
        )
