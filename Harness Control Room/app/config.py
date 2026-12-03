"""Runtime configuration backed by the project JSON file."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from threading import RLock
from typing import Any

CONFIG_PATH = Path(__file__).parents[1] / "config" / "harness_config.json"
_lock = RLock()
_runtime: dict[str, Any] | None = None


def _file_config() -> dict[str, Any]:
    """Read and validate the immutable configuration source."""
    data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if len(data) != 27:
        raise ValueError("harness_config.json must contain exactly 27 keys")
    return data


def load_config() -> dict[str, Any]:
    """Return a copy of the current live configuration."""
    global _runtime
    with _lock:
        if _runtime is None:
            _runtime = _file_config()
        return copy.deepcopy(_runtime)


def update_config(values: dict[str, Any]) -> dict[str, Any]:
    """Update known live keys without modifying the JSON file."""
    global _runtime
    with _lock:
        current = load_config()
        unknown = set(values) - set(current) - {"scenario"}
        if unknown:
            raise ValueError(f"unknown config keys: {sorted(unknown)}")
        current.update(values)
        _runtime = current
        return copy.deepcopy(current)


def reset_config() -> dict[str, Any]:
    """Restore live values from the JSON file."""
    global _runtime
    with _lock:
        _runtime = _file_config()
        return copy.deepcopy(_runtime)
