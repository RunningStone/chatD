"""Unit tests for configuration module."""

import tempfile
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from chatD.infrastructure.config import (
    AppConfig,
    AudioConfig,
    ConfigFileNotFoundError,
    ConfigParseError,
    ModelConfig,
)


class TestAudioConfig:
    """Test AudioConfig."""

    def test_load_from_yaml_valid(self, tmp_path: Path):
        """Test loading valid YAML configuration."""
        config_file = tmp_path / "config.yaml"
        config_data = {
            "sample_rate": 16000,
            "channels": 1,
            "chunk_size": 1024,
            "vad_threshold": 0.5,
            "silence_duration": 0.8,
            "input_device": "default",
            "output_device": "default",
        }

        with open(config_file, "w") as f:
            yaml.dump(config_data, f)

        config = AudioConfig.load(config_file)

        assert config.sample_rate == 16000
        assert config.channels == 1
        assert config.chunk_size == 1024
        assert config.vad_threshold == 0.5
        assert config.silence_duration == 0.8

    def test_load_from_yaml_missing_file(self):
        """Test loading from non-existent file."""
        with pytest.raises(ConfigFileNotFoundError):
            AudioConfig.load("nonexistent.yaml")

    def test_load_from_yaml_invalid_format(self, tmp_path: Path):
        """Test loading invalid YAML format."""
        config_file = tmp_path / "invalid.yaml"
        with open(config_file, "w") as f:
            f.write("sample_rate: [invalid")

        with pytest.raises(ConfigParseError):
            AudioConfig.load(config_file)

    @pytest.mark.parametrize("sample_rate", [8000, 16000, 48000])
    def test_sample_rate_valid_range(self, sample_rate: int):
        """Test valid sample rates."""
        config = AudioConfig(sample_rate=sample_rate)
        assert config.sample_rate == sample_rate

    def test_sample_rate_below_min(self):
        """Test sample rate below minimum."""
        with pytest.raises(ValidationError):
            AudioConfig(sample_rate=7999)

    def test_sample_rate_above_max(self):
        """Test sample rate above maximum."""
        with pytest.raises(ValidationError):
            AudioConfig(sample_rate=48001)

    @pytest.mark.parametrize("threshold", [0.0, 0.5, 1.0])
    def test_vad_threshold_valid(self, threshold: float):
        """Test valid VAD thresholds."""
        config = AudioConfig(vad_threshold=threshold)
        assert config.vad_threshold == threshold

    def test_vad_threshold_negative(self):
        """Test negative VAD threshold."""
        with pytest.raises(ValidationError):
            AudioConfig(vad_threshold=-0.1)

    @pytest.mark.parametrize("duration", [0.3, 1.5, 3.0])
    def test_silence_duration_valid(self, duration: float):
        """Test valid silence durations."""
        config = AudioConfig(silence_duration=duration)
        assert config.silence_duration == duration


class TestModelConfig:
    """Test ModelConfig."""

    def test_max_tokens_zero(self):
        """Test max_tokens = 0."""
        with pytest.raises(ValidationError):
            ModelConfig(max_tokens=0)

    def test_max_tokens_negative(self):
        """Test negative max_tokens."""
        with pytest.raises(ValidationError):
            ModelConfig(max_tokens=-1)

    def test_max_tokens_exceeds_limit(self):
        """Test max_tokens exceeds limit."""
        with pytest.raises(ValidationError):
            ModelConfig(max_tokens=4097)

    @pytest.mark.parametrize("temperature", [0.0, 0.7, 2.0])
    def test_temperature_valid(self, temperature: float):
        """Test valid temperatures."""
        config = ModelConfig(temperature=temperature)
        assert config.temperature == temperature

    def test_context_limit_exceeds_model(self):
        """Test context limit exceeds model maximum."""
        with pytest.raises(ValidationError):
            ModelConfig(context_limit=17000)

    def test_invalid_vllm_url(self):
        """Test invalid vLLM URL."""
        with pytest.raises(ValidationError):
            ModelConfig(vllm_url="not-a-url")


class TestAppConfig:
    """Test AppConfig."""

    def test_load_full_config(self, tmp_path: Path):
        """Test loading full application configuration."""
        config_file = tmp_path / "config.yaml"
        config_data = {
            "log_level": "DEBUG",
            "audio": {
                "sample_rate": 16000,
                "channels": 1,
            },
            "model": {
                "model_name": "Qwen/Qwen3-Omni-7B",
                "vllm_url": "http://localhost:8901",
            },
            "memory": {
                "storage_path": "/tmp/memory",
            },
            "router": {
                "confidence_threshold": 0.7,
            },
        }

        with open(config_file, "w") as f:
            yaml.dump(config_data, f)

        config = AppConfig.load(config_file)

        assert config.log_level == "DEBUG"
        assert config.audio.sample_rate == 16000
        assert config.model.vllm_url == "http://localhost:8901"
        assert config.router.confidence_threshold == 0.7
