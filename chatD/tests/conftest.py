"""Pytest configuration and fixtures."""

import pytest


@pytest.fixture
def sample_audio_data():
    """Sample audio data for testing."""
    import numpy as np

    # Generate 1 second of silence at 16kHz
    samples = 16000
    return np.zeros(samples, dtype=np.int16).tobytes()


@pytest.fixture
def mock_config():
    """Mock configuration for testing."""
    from chatD.infrastructure import AppConfig, AudioConfig, ModelConfig, RouterConfig

    return AppConfig(
        audio=AudioConfig(),
        model=ModelConfig(),
        router=RouterConfig(),
        log_level="DEBUG",
    )
