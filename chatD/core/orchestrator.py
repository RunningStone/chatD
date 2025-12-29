"""Orchestrator for coordinating all components."""

from __future__ import annotations

import asyncio
from typing import Optional

from ..audio import (
    AudioFrame,
    IAudioInput,
    IAudioOutput,
    IVAD,
    VADState,
    VADStateMachine,
)
from ..infrastructure import EventBus, get_logger, publish, AudioStartEvent, AudioEndEvent
from .router import Router
from .thinker import IThinker
from .types import Message, MessageRole, OrchestratorState, ThinkRequest

logger = get_logger(__name__)


class OrchestratorError(Exception):
    """Orchestrator error."""


class Orchestrator:
    """Orchestrator coordinates all components for end-to-end dialogue."""

    def __init__(
        self,
        audio_input: IAudioInput,
        audio_output: IAudioOutput,
        vad: VADStateMachine,
        thinker: IThinker,
        router: Router,
    ):
        """Initialize orchestrator.

        Args:
            audio_input: Audio input interface
            audio_output: Audio output interface
            vad: VAD state machine
            thinker: Thinker interface
            router: Router
        """
        self.audio_input = audio_input
        self.audio_output = audio_output
        self.vad = vad
        self.thinker = thinker
        self.router = router

        self._state = OrchestratorState.IDLE
        self._running = False
        self._task: Optional[asyncio.Task] = None

        # Event bus
        self.event_bus = EventBus.get_instance()

    async def start(self) -> None:
        """Start orchestrator.

        Raises:
            OrchestratorError: If already running
        """
        if self._running:
            raise OrchestratorError("Orchestrator is already running")

        logger.info("Starting orchestrator")
        self._running = True
        self._state = OrchestratorState.IDLE

        # Start components
        self.audio_input.start()

        # Start main loop
        self._task = asyncio.create_task(self._main_loop())

        logger.info("Orchestrator started")

    async def stop(self) -> None:
        """Stop orchestrator.

        Raises:
            OrchestratorError: If not running
        """
        if not self._running:
            raise OrchestratorError("Orchestrator is not running")

        logger.info("Stopping orchestrator")
        self._running = False

        # Cancel main loop
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        # Stop components
        self.audio_input.stop()
        self.audio_output.stop()

        self._state = OrchestratorState.IDLE
        logger.info("Orchestrator stopped")

    def pause(self) -> None:
        """Pause orchestrator."""
        if self._state != OrchestratorState.PAUSED:
            self._state = OrchestratorState.PAUSED
            logger.info("Orchestrator paused")

    def resume(self) -> None:
        """Resume orchestrator."""
        if self._state == OrchestratorState.PAUSED:
            self._state = OrchestratorState.IDLE
            logger.info("Orchestrator resumed")

    def get_state(self) -> OrchestratorState:
        """Get current state."""
        return self._state

    async def _main_loop(self) -> None:
        """Main processing loop."""
        logger.info("Main loop started")

        try:
            while self._running:
                if self._state == OrchestratorState.PAUSED:
                    await asyncio.sleep(0.1)
                    continue

                # Read audio frame
                frame = self.audio_input.read()
                if frame is None:
                    await asyncio.sleep(0.01)
                    continue

                # Update VAD
                self._state = OrchestratorState.LISTENING
                transition = self.vad.update(frame)

                if transition and transition.to_state == VADState.IDLE:
                    # Speech ended, process it
                    audio = self.vad.get_accumulated_audio()
                    if audio:
                        logger.info(f"Processing speech: {audio.duration_ms:.1f}ms")

                        # Publish event
                        publish(AudioEndEvent(
                            source="orchestrator",
                            duration_ms=audio.duration_ms,
                        ))

                        # Process audio
                        await self._process_audio(audio)

                        # Clear accumulated audio
                        self.vad.clear_accumulated_audio()

                    self._state = OrchestratorState.IDLE

                # Small sleep to prevent busy loop
                await asyncio.sleep(0.01)

        except asyncio.CancelledError:
            logger.info("Main loop cancelled")
            raise
        except Exception as e:
            logger.exception(f"Error in main loop: {e}")
            self._state = OrchestratorState.ERROR
            raise

    async def _process_audio(self, audio: AudioFrame) -> None:
        """Process audio input.

        Args:
            audio: Audio frame to process
        """
        try:
            self._state = OrchestratorState.PROCESSING

            # Create think request
            # TODO: Add context from memory
            request = ThinkRequest(
                messages=[
                    Message(
                        role=MessageRole.SYSTEM,
                        content="You are a helpful voice assistant.",
                    )
                ],
                audio_input=audio,
                output_audio=True,
            )

            # Get response from thinker
            response = await self.thinker.think(request)

            logger.info(f"Got response: {response.text[:100]}...")

            # Play audio response if available
            if response.audio:
                self._state = OrchestratorState.RESPONDING
                await self.audio_output.play_async(response.audio)

            # TODO: Save to history

        except Exception as e:
            logger.exception(f"Error processing audio: {e}")
            self._state = OrchestratorState.ERROR

        finally:
            self._state = OrchestratorState.IDLE
