"""Training cost estimates driven only by configuration prices."""
from __future__ import annotations

from typing import Any


def estimate_cost(input_tokens: int, output_tokens: int, cfg: dict[str, Any]) -> float:
    """Compute the configured input and output token estimate."""
    return input_tokens / 1000 * cfg["price_in_per_1k"] + output_tokens / 1000 * cfg["price_out_per_1k"]
