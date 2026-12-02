"""Injectable wall and monotonic time for deterministic tests."""
from __future__ import annotations

import time
from threading import RLock

_instant = False
_offset = 0.0
_lock = RLock()


def set_instant(enabled: bool = True) -> None:
    """Use virtual time when enabled."""
    global _instant, _offset
    with _lock:
        _instant, _offset = enabled, 0.0


def sleep(seconds: float) -> None:
    """Sleep in production or advance virtual time in tests."""
    global _offset
    if seconds <= 0:
        return
    with _lock:
        if _instant:
            _offset += seconds
            return
    time.sleep(seconds)


def is_instant() -> bool:
    """Return whether virtual time is currently enabled."""
    with _lock:
        return _instant


def now() -> float:
    """Return the current injectable wall-clock timestamp."""
    with _lock:
        return time.time() + (_offset if _instant else 0.0)


def monotonic() -> float:
    """Return the current injectable monotonic timestamp."""
    with _lock:
        return time.monotonic() + (_offset if _instant else 0.0)
