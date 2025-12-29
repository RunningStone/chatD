"""Main entry point for Voice Agent."""

import argparse
import asyncio
import signal
import sys
from pathlib import Path
from typing import Optional

from .audio import MockAudioInput, MockAudioOutput, SimpleVAD, VADStateMachine
from .core import MockThinker, Orchestrator, Router
from .infrastructure import (
    AppConfig,
    ConfigFileNotFoundError,
    LogConfig,
    LoggerFactory,
    get_logger,
)

# Global orchestrator instance for signal handling
_orchestrator: Optional[Orchestrator] = None


def setup_signal_handlers(orchestrator: Orchestrator) -> None:
    """Setup signal handlers for graceful shutdown.

    Args:
        orchestrator: Orchestrator instance
    """
    global _orchestrator
    _orchestrator = orchestrator

    def signal_handler(sig, frame):
        """Handle shutdown signals."""
        logger = get_logger(__name__)
        logger.info(f"Received signal {sig}, shutting down...")

        # Stop orchestrator
        if _orchestrator:
            asyncio.create_task(_orchestrator.stop())

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)


async def run_agent(config_path: Path) -> None:
    """Run the voice agent.

    Args:
        config_path: Path to configuration file
    """
    logger = get_logger(__name__)

    try:
        # Load configuration
        logger.info(f"Loading configuration from {config_path}")
        config = AppConfig.load(config_path)

        # Configure logger
        LoggerFactory.configure(
            LogConfig(
                level=config.log_level,
                log_dir=config.memory.storage_path.parent / "logs",
            )
        )

        logger.info("Voice Agent starting...")
        logger.info(f"Configuration loaded: {config.to_dict()}")

        # Create components
        audio_input = MockAudioInput(
            sample_rate=config.audio.sample_rate,
            channels=config.audio.channels,
            chunk_size=config.audio.chunk_size,
        )

        audio_output = MockAudioOutput()

        vad = SimpleVAD(
            threshold=config.audio.vad_threshold,
            sample_rate=config.audio.sample_rate,
        )

        vad_sm = VADStateMachine(
            vad=vad,
            silence_duration_ms=config.audio.silence_duration * 1000,
            sample_rate=config.audio.sample_rate,
            chunk_size=config.audio.chunk_size,
        )

        thinker = MockThinker(config=config.model)

        router = Router(config=config.router)

        # Create orchestrator
        orchestrator = Orchestrator(
            audio_input=audio_input,
            audio_output=audio_output,
            vad=vad_sm,
            thinker=thinker,
            router=router,
        )

        # Setup signal handlers
        setup_signal_handlers(orchestrator)

        # Start orchestrator
        logger.info("Starting orchestrator...")
        await orchestrator.start()

        logger.info("Voice Agent is running. Press Ctrl+C to stop.")

        # Keep running
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received")

        # Stop orchestrator
        logger.info("Stopping orchestrator...")
        await orchestrator.stop()

        logger.info("Voice Agent stopped")

    except ConfigFileNotFoundError as e:
        logger.error(f"Configuration file not found: {e}")
        logger.info(f"Please create a configuration file at {config_path}")
        logger.info("You can copy config.example.yaml as a starting point")
        sys.exit(1)

    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        sys.exit(1)


def main() -> None:
    """Main entry point."""
    # Parse arguments
    parser = argparse.ArgumentParser(description="Voice Agent - Local voice assistant")
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=Path.home() / ".voice-agent" / "config.yaml",
        help="Path to configuration file",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="Voice Agent 0.1.0",
    )

    args = parser.parse_args()

    # Initialize logger (basic config before loading full config)
    LoggerFactory.configure(LogConfig())
    logger = get_logger(__name__)

    logger.info("=" * 60)
    logger.info("Voice Agent v0.1.0")
    logger.info("Local voice assistant powered by Qwen3-Omni")
    logger.info("=" * 60)

    # Run agent
    try:
        asyncio.run(run_agent(args.config))
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
