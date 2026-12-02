"""Thread-safe in-memory and optional JSONL audit trail."""
from __future__ import annotations

import json
from pathlib import Path
from threading import RLock
from typing import Any

from . import clock


class Tracer:
    """Collect normalized events and optionally persist each event."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None
        self.events: list[dict[str, Any]] = []
        self._lock = RLock()

    def record(self, request_id: str, layer: str, action: str, *, tool: str | None = None,
               latency: float = 0.0, cost: float = 0.0, **details: Any) -> dict[str, Any]:
        """Append one complete audit event."""
        event = {"timestamp": clock.now(), "request_id": request_id, "layer": layer,
                 "tool": tool, "action": action, "latency": latency, "cost": cost, **details}
        with self._lock:
            self.events.append(event)
            if self.path:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(event, default=str) + "\n")
        return event

    def for_request(self, request_id: str) -> list[dict[str, Any]]:
        """Return the recorded path for one request."""
        with self._lock:
            return [event.copy() for event in self.events if event["request_id"] == request_id]

    def clear(self) -> None:
        """Clear memory and the configured trace file."""
        with self._lock:
            self.events.clear()
            if self.path and self.path.exists():
                self.path.unlink()
