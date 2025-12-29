"""Event bus module for publish/subscribe pattern."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Optional

from .logger import get_logger

logger = get_logger(__name__)


@dataclass
class Event:
    """Base event class."""

    event_type: str
    source: str = ""
    timestamp: datetime = field(default_factory=datetime.now)
    data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AudioStartEvent(Event):
    """Audio start event."""

    event_type: str = "audio.start"


@dataclass
class AudioEndEvent(Event):
    """Audio end event."""

    event_type: str = "audio.end"
    duration_ms: float = 0.0


@dataclass
class ResponseStartEvent(Event):
    """Response start event."""

    event_type: str = "response.start"
    request_id: str = ""


@dataclass
class ResponseChunkEvent(Event):
    """Response chunk event."""

    event_type: str = "response.chunk"
    chunk: str = ""


@dataclass
class ResponseEndEvent(Event):
    """Response end event."""

    event_type: str = "response.end"
    text: str = ""
    latency_ms: float = 0.0


@dataclass
class GPUWarningEvent(Event):
    """GPU warning event."""

    event_type: str = "gpu.warning"
    used_mib: int = 0
    total_mib: int = 0


@dataclass
class GPUCriticalEvent(Event):
    """GPU critical event."""

    event_type: str = "gpu.critical"
    used_mib: int = 0
    total_mib: int = 0


@dataclass
class RouteExternalEvent(Event):
    """Route to external model event."""

    event_type: str = "route.external"
    target: str = ""
    reason: str = ""


@dataclass
class ToolExecuteEvent(Event):
    """Tool execute event."""

    event_type: str = "tool.execute"
    tool_name: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolResultEvent(Event):
    """Tool result event."""

    event_type: str = "tool.result"
    tool_name: str = ""
    success: bool = False
    execution_time_ms: float = 0.0
    result: Any = None


EventHandler = Callable[[Event], None]
AsyncEventHandler = Callable[[Event], Awaitable[None]]


class EventBus:
    """Event bus for publish/subscribe pattern."""

    _instance: Optional["EventBus"] = None
    _subscribers: Dict[str, List[EventHandler | AsyncEventHandler]]

    def __new__(cls) -> "EventBus":
        """Ensure singleton instance."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._subscribers = {}
        return cls._instance

    @classmethod
    def get_instance(cls) -> "EventBus":
        """Get singleton instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def subscribe(self, event_type: str, handler: EventHandler | AsyncEventHandler) -> None:
        """Subscribe to event type.

        Args:
            event_type: Type of event to subscribe to
            handler: Handler function to call when event is published
        """
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []

        self._subscribers[event_type].append(handler)
        logger.debug(f"Subscribed to {event_type}: {handler.__name__}")

    def unsubscribe(self, event_type: str, handler: EventHandler | AsyncEventHandler) -> None:
        """Unsubscribe from event type.

        Args:
            event_type: Type of event to unsubscribe from
            handler: Handler function to remove
        """
        if event_type in self._subscribers:
            try:
                self._subscribers[event_type].remove(handler)
                logger.debug(f"Unsubscribed from {event_type}: {handler.__name__}")
            except ValueError:
                logger.warning(
                    f"Handler {handler.__name__} not found in subscribers for {event_type}"
                )

    def publish(self, event: Event) -> None:
        """Publish event to subscribers.

        Args:
            event: Event to publish
        """
        event_type = event.event_type
        logger.debug(f"Publishing event: {event_type} from {event.source}")

        if event_type not in self._subscribers:
            logger.debug(f"No subscribers for event type: {event_type}")
            return

        for handler in self._subscribers[event_type]:
            try:
                if asyncio.iscoroutinefunction(handler):
                    # For async handlers, schedule them
                    asyncio.create_task(handler(event))
                else:
                    # For sync handlers, call directly
                    handler(event)
            except Exception as e:
                logger.exception(
                    f"Error in event handler {handler.__name__} for {event_type}: {e}"
                )

    async def publish_async(self, event: Event) -> None:
        """Publish event asynchronously.

        Args:
            event: Event to publish
        """
        event_type = event.event_type
        logger.debug(f"Publishing async event: {event_type} from {event.source}")

        if event_type not in self._subscribers:
            logger.debug(f"No subscribers for event type: {event_type}")
            return

        tasks = []
        for handler in self._subscribers[event_type]:
            try:
                if asyncio.iscoroutinefunction(handler):
                    tasks.append(handler(event))
                else:
                    # Wrap sync handler in async
                    tasks.append(asyncio.to_thread(handler, event))
            except Exception as e:
                logger.exception(
                    f"Error in event handler {handler.__name__} for {event_type}: {e}"
                )

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    def clear_subscribers(self, event_type: Optional[str] = None) -> None:
        """Clear subscribers.

        Args:
            event_type: Event type to clear. If None, clear all.
        """
        if event_type is None:
            self._subscribers.clear()
            logger.info("Cleared all event subscribers")
        elif event_type in self._subscribers:
            self._subscribers[event_type].clear()
            logger.info(f"Cleared subscribers for {event_type}")


# Convenience functions
def subscribe(event_type: str, handler: EventHandler | AsyncEventHandler) -> None:
    """Subscribe to event type."""
    EventBus.get_instance().subscribe(event_type, handler)


def unsubscribe(event_type: str, handler: EventHandler | AsyncEventHandler) -> None:
    """Unsubscribe from event type."""
    EventBus.get_instance().unsubscribe(event_type, handler)


def publish(event: Event) -> None:
    """Publish event."""
    EventBus.get_instance().publish(event)


async def publish_async(event: Event) -> None:
    """Publish event asynchronously."""
    await EventBus.get_instance().publish_async(event)
