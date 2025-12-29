"""Configuration management module."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Callable, Dict, List, Literal, Optional, TypeVar

import yaml
from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

T = TypeVar("T", bound="BaseConfig")


class ConfigError(Exception):
    """Base exception for configuration errors."""


class ConfigFileNotFoundError(ConfigError):
    """Configuration file not found."""


class ConfigParseError(ConfigError):
    """Configuration parsing error."""


class ValidationError(ConfigError):
    """Configuration validation error."""


class BaseConfig(BaseSettings, ABC):
    """Base configuration class."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @classmethod
    def load(cls: type[T], config_path: str | Path) -> T:
        """Load configuration from YAML file.

        Args:
            config_path: Path to configuration file

        Returns:
            Configuration instance

        Raises:
            ConfigFileNotFoundError: If file doesn't exist
            ConfigParseError: If file format is invalid
        """
        path = Path(config_path)
        if not path.exists():
            raise ConfigFileNotFoundError(f"Configuration file not found: {path}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ConfigParseError(f"Failed to parse YAML: {e}")

        try:
            return cls(**data)
        except Exception as e:
            raise ValidationError(f"Configuration validation failed: {e}")

    def validate(self) -> bool:
        """Validate configuration.

        Returns:
            True if valid

        Raises:
            ValidationError: If validation fails
        """
        return True

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary.

        Returns:
            Configuration as dictionary
        """
        return self.model_dump()


class AudioConfig(BaseConfig):
    """Audio configuration."""

    sample_rate: int = Field(default=16000, ge=8000, le=48000)
    channels: int = Field(default=1, ge=1, le=2)
    chunk_size: int = Field(default=1024, ge=256, le=4096)
    vad_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    silence_duration: float = Field(default=0.8, ge=0.3, le=3.0)
    input_device: str = Field(default="default")
    output_device: str = Field(default="default")


class ModelConfig(BaseConfig):
    """Model configuration."""

    model_name: str = Field(default="Qwen/Qwen3-Omni-7B")
    vllm_url: str = Field(default="http://localhost:8901")
    max_tokens: int = Field(default=1024, ge=1, le=4096)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    context_limit: int = Field(default=14000, ge=1000, le=16000)
    speaker: Literal["Chelsie", "Ethan", "Aiden"] = Field(default="Chelsie")

    @field_validator("context_limit")
    @classmethod
    def validate_context_limit(cls, v: int) -> int:
        """Validate context limit doesn't exceed model maximum."""
        if v > 16384:
            raise ValueError(f"context_limit exceeds model maximum (16384), got {v}")
        return v

    @field_validator("vllm_url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Validate URL format."""
        if not v.startswith(("http://", "https://")):
            raise ValueError(f"Invalid URL format: {v}")
        return v


class MemoryConfig(BaseConfig):
    """Memory configuration."""

    storage_path: Path = Field(default=Path.home() / ".voice-agent" / "memory")
    db_name: str = Field(default="history.db")
    max_session_tokens: int = Field(default=8000, ge=1000, le=14000)
    compress_threshold: int = Field(default=6000)
    recent_turns_keep: int = Field(default=3, ge=1, le=10)
    embedding_provider: Literal["synthetic", "ollama"] = Field(default="synthetic")

    @field_validator("compress_threshold")
    @classmethod
    def validate_compress_threshold(cls, v: int, info) -> int:
        """Validate compress threshold is less than max session tokens."""
        values = info.data
        if "max_session_tokens" in values and v >= values["max_session_tokens"]:
            raise ValueError(
                f"compress_threshold must be < max_session_tokens, "
                f"got {v} >= {values['max_session_tokens']}"
            )
        return v


class RouterConfig(BaseConfig):
    """Router configuration."""

    confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    daily_budget_usd: float = Field(default=1.0, ge=0.0, le=100.0)
    claude_api_key: str = Field(default="")
    claude_model: str = Field(default="claude-sonnet-4-20250514")
    enable_external: bool = Field(default=True)


class AppConfig(BaseConfig):
    """Application configuration."""

    audio: AudioConfig = Field(default_factory=AudioConfig)
    model: ModelConfig = Field(default_factory=ModelConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    router: RouterConfig = Field(default_factory=RouterConfig)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(default="INFO")

    @classmethod
    def load(cls, config_path: str | Path) -> "AppConfig":
        """Load application configuration from YAML file."""
        path = Path(config_path)
        if not path.exists():
            raise ConfigFileNotFoundError(f"Configuration file not found: {path}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ConfigParseError(f"Failed to parse YAML: {e}")

        try:
            return cls(
                audio=AudioConfig(**data.get("audio", {})),
                model=ModelConfig(**data.get("model", {})),
                memory=MemoryConfig(**data.get("memory", {})),
                router=RouterConfig(**data.get("router", {})),
                log_level=data.get("log_level", "INFO"),
            )
        except Exception as e:
            raise ValidationError(f"Configuration validation failed: {e}")


class ConfigManager:
    """Singleton configuration manager."""

    _instance: Optional["ConfigManager"] = None
    _configs: Dict[str, BaseConfig] = {}
    _watchers: List[Callable[[str, BaseConfig], None]] = []

    def __new__(cls) -> "ConfigManager":
        """Ensure singleton instance."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def get_instance(cls) -> "ConfigManager":
        """Get singleton instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def get(self, key: str) -> BaseConfig:
        """Get configuration by key.

        Args:
            key: Configuration key

        Returns:
            Configuration object

        Raises:
            KeyError: If key doesn't exist
        """
        if key not in self._configs:
            raise KeyError(f"Configuration not found: {key}")
        return self._configs[key]

    def set(self, key: str, config: BaseConfig) -> None:
        """Set configuration.

        Args:
            key: Configuration key
            config: Configuration object
        """
        self._configs[key] = config
        self._notify_watchers(key, config)

    def reload(self) -> None:
        """Reload all configurations."""
        # TODO: Implement hot reload
        pass

    def watch(self, callback: Callable[[str, BaseConfig], None]) -> None:
        """Watch for configuration changes.

        Args:
            callback: Callback function called when config changes
        """
        self._watchers.append(callback)

    def _notify_watchers(self, key: str, config: BaseConfig) -> None:
        """Notify watchers of configuration changes."""
        for callback in self._watchers:
            try:
                callback(key, config)
            except Exception as e:
                # Log error but don't propagate
                print(f"Error in config watcher: {e}")
