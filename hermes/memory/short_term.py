"""
Short-term memory — holds the current session execution context in-process.
"""

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Deque, Optional


@dataclass
class MemoryEntry:
    timestamp: str
    role: str           # "user" | "agent" | "system"
    content: str
    metadata: dict = field(default_factory=dict)


class ShortTermMemory:
    """Ring-buffer backed session context."""

    def __init__(self, max_entries: int = 500):
        self._buf: Deque[MemoryEntry] = deque(maxlen=max_entries)

    def store(self, role: str, content: str, **metadata) -> None:
        self._buf.append(MemoryEntry(
            timestamp=datetime.utcnow().isoformat(),
            role=role,
            content=content,
            metadata=metadata,
        ))

    def retrieve(self, n: int = 20) -> list[MemoryEntry]:
        return list(self._buf)[-n:]

    def last(self) -> Optional[MemoryEntry]:
        return self._buf[-1] if self._buf else None

    def clear(self) -> None:
        self._buf.clear()

    def as_messages(self, n: int = 20) -> list[dict]:
        """Return last n entries formatted as Anthropic message dicts."""
        out = []
        for e in self.retrieve(n):
            role = "user" if e.role == "user" else "assistant"
            out.append({"role": role, "content": e.content})
        return out

    def __len__(self) -> int:
        return len(self._buf)
