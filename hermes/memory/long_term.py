"""
Long-term memory — JSON-lines log written to disk for persistence and auditing.
Supports keyword retrieval without an external vector DB dependency.
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from hermes.config.settings import DB_DIR, MEMORY_MAX_ENTRIES


class LongTermMemory:
    """Append-only JSONL store with simple keyword search."""

    def __init__(self, name: str = "default", base_dir: Optional[Path] = None):
        root = base_dir if base_dir is not None else DB_DIR
        self._path = root / f"memory_{name}.jsonl"
        self._path.touch(exist_ok=True)

    # ------------------------------------------------------------------ write
    def store(self, role: str, content: str, tags: Optional[list[str]] = None, **meta) -> None:
        record = {
            "ts": datetime.utcnow().isoformat(),
            "role": role,
            "content": content,
            "tags": tags or [],
            **meta,
        }
        with open(self._path, "a") as f:
            f.write(json.dumps(record) + "\n")
        self._trim()

    # ------------------------------------------------------------------ read
    def retrieve_all(self) -> list[dict]:
        lines = self._path.read_text().splitlines()
        return [json.loads(l) for l in lines if l.strip()]

    def search(self, query: str, top_k: int = 10) -> list[dict]:
        """Keyword search across content field (case-insensitive)."""
        terms = query.lower().split()
        results = []
        for record in reversed(self.retrieve_all()):
            text = record.get("content", "").lower()
            if all(t in text for t in terms):
                results.append(record)
                if len(results) >= top_k:
                    break
        return results

    def recent(self, n: int = 50) -> list[dict]:
        all_records = self.retrieve_all()
        return all_records[-n:]

    # ------------------------------------------------------------------ util
    def _trim(self) -> None:
        """Keep file size bounded."""
        lines = self._path.read_text().splitlines()
        if len(lines) > MEMORY_MAX_ENTRIES:
            self._path.write_text("\n".join(lines[-MEMORY_MAX_ENTRIES:]) + "\n")

    def stats(self) -> dict:
        records = self.retrieve_all()
        return {"total": len(records), "path": str(self._path)}
