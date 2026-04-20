"""
Event-driven inter-agent communication bus (JSON messages, in-process pub/sub).
"""

import json
import logging
import threading
from collections import defaultdict
from datetime import datetime
from typing import Any, Callable

logger = logging.getLogger("hermes.bus")


class Event:
    def __init__(self, topic: str, payload: dict, sender: str = "system"):
        self.topic   = topic
        self.payload = payload
        self.sender  = sender
        self.ts      = datetime.utcnow().isoformat()

    def to_json(self) -> str:
        return json.dumps({
            "topic":   self.topic,
            "sender":  self.sender,
            "ts":      self.ts,
            "payload": self.payload,
        }, default=str)

    def __repr__(self) -> str:
        return f"Event(topic={self.topic!r}, sender={self.sender!r})"


class EventBus:
    """Thread-safe publish / subscribe bus."""

    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)
        self._lock = threading.Lock()
        self._history: list[Event] = []

    def subscribe(self, topic: str, handler: Callable[[Event], None]) -> None:
        with self._lock:
            self._subscribers[topic].append(handler)
        logger.debug("Subscribed to topic '%s'", topic)

    def unsubscribe(self, topic: str, handler: Callable) -> None:
        with self._lock:
            self._subscribers[topic] = [
                h for h in self._subscribers[topic] if h is not handler
            ]

    def publish(self, topic: str, payload: dict, sender: str = "system") -> None:
        event = Event(topic, payload, sender)
        with self._lock:
            self._history.append(event)
            handlers = list(self._subscribers.get(topic, []))
            wildcard  = list(self._subscribers.get("*", []))

        logger.debug("Publishing %s", event)
        for handler in handlers + wildcard:
            try:
                handler(event)
            except Exception as exc:
                logger.error("Handler error on topic %s: %s", topic, exc)

    def history(self, topic: str | None = None, last: int = 50) -> list[Event]:
        with self._lock:
            events = self._history if topic is None else [
                e for e in self._history if e.topic == topic
            ]
        return events[-last:]


# Module-level singleton
bus = EventBus()
