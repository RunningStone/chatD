"""Logging module using Loguru."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from loguru import logger


class LogConfig:
    """Logger configuration."""

    def __init__(
        self,
        level: str = "INFO",
        log_dir: Optional[Path] = None,
        rotation: str = "10 MB",
        retention: str = "1 week",
        format_string: Optional[str] = None,
    ):
        """Initialize logger configuration.

        Args:
            level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            log_dir: Directory for log files
            rotation: Log rotation policy
            retention: Log retention policy
            format_string: Custom format string
        """
        self.level = level
        self.log_dir = log_dir or Path.home() / ".voice-agent" / "logs"
        self.rotation = rotation
        self.retention = retention
        self.format_string = format_string or (
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{module}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level> | "
            "{extra}"
        )


class LoggerFactory:
    """Factory for creating loggers."""

    _configured = False
    _config: Optional[LogConfig] = None

    @classmethod
    def configure(cls, config: LogConfig) -> None:
        """Configure the logger.

        Args:
            config: Logger configuration
        """
        if cls._configured:
            # Remove existing handlers
            logger.remove()

        cls._config = config

        # Ensure log directory exists
        config.log_dir.mkdir(parents=True, exist_ok=True)

        # Add console handler
        logger.add(
            sys.stderr,
            format=config.format_string,
            level=config.level,
            colorize=True,
        )

        # Add file handler
        logger.add(
            config.log_dir / "agent.log",
            format=config.format_string,
            level=config.level,
            rotation=config.rotation,
            retention=config.retention,
            encoding="utf-8",
            enqueue=True,  # Thread-safe
        )

        cls._configured = True

    @classmethod
    def create(cls, name: str) -> logger:
        """Create a logger instance.

        Args:
            name: Logger name

        Returns:
            Logger instance
        """
        if not cls._configured:
            cls.configure(LogConfig())

        return logger.bind(module=name)

    @classmethod
    def get_logger(cls, name: str) -> logger:
        """Get logger instance (alias for create).

        Args:
            name: Logger name

        Returns:
            Logger instance
        """
        return cls.create(name)


# Convenience function
def get_logger(name: str) -> logger:
    """Get logger instance.

    Args:
        name: Logger name

    Returns:
        Logger instance
    """
    return LoggerFactory.get_logger(name)
