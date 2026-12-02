"""Per-tool deterministic fault injection."""
from __future__ import annotations

import random
from typing import Any

from . import clock

TOOL_NAMES = ("inventory_lookup", "order_status", "carrier_eta", "price_check", "policy_search", "ticket_create")
FAULT_KINDS = ("none", "latency", "error", "timeout", "bad_data")
faults = {name: "none" for name in TOOL_NAMES}
_rng = random.Random(7)
_timeout_s = 4.0


class ToolError(RuntimeError):
    """A controlled dependency or tool failure."""


def configure(timeout_s: float) -> None:
    """Set the timeout duration used by timeout faults."""
    global _timeout_s
    _timeout_s = float(timeout_s)


def set_fault(tool: str, kind: str) -> None:
    """Assign a supported fault to a known tool."""
    if tool not in faults or kind not in FAULT_KINDS:
        raise ValueError("unknown tool or fault kind")
    faults[tool] = kind


def clear_faults() -> None:
    """Disable every injected fault."""
    for tool in faults:
        faults[tool] = "none"


def apply_fault(tool: str) -> Any:
    """Apply delay/failure and return a bad-data marker when requested."""
    kind = faults.get(tool, "none")
    if kind == "latency":
        clock.sleep(_rng.uniform(2, 5))
    elif kind == "error":
        raise ToolError(f"injected error in {tool}")
    elif kind == "timeout":
        clock.sleep(_timeout_s + 0.1)
        raise TimeoutError(f"{tool} timed out")
    elif kind == "bad_data":
        return {"invalid": object()}
    return None
