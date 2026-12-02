"""Synchronous, asynchronous and federated flow simulations for the dashboard."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from . import clock
from .faults import faults

FLOW_MODES = ("synchronous", "asynchronous", "federated")
FLOW_TIMEOUT = 1.5
TOOL_LATENCIES = {"order": 0.4, "inventory": 0.6, "carrier": 0.9}
TOOL_FAULTS = {"order": "order_status", "inventory": "inventory_lookup", "carrier": "carrier_eta"}
REGION_LATENCIES = {"West": 0.5, "Central": 0.7, "East": 0.9}


@dataclass
class RegionNode:
    """Private region node that returns summaries only."""

    name: str
    latency: float
    orders: list[dict[str, int]]
    down: bool = False

    async def summarize(self) -> dict[str, Any]:
        """Return an aggregate without exposing raw rows."""
        await _async_delay(3.0 if self.down else self.latency)
        if self.down:
            raise TimeoutError(f"{self.name} unavailable")
        late = [row["days_late"] for row in self.orders if row["days_late"] > 0]
        return {"region": self.name, "late_count": len(late),
                "avg_days_late": round(sum(late) / len(late), 2) if late else 0.0,
                "rows_shared": 0}


def run_flow(mode: str, tracer: Any, request_id: str) -> dict[str, Any]:
    """Run the selected flow and return dashboard metrics."""
    if mode == "asynchronous":
        return asyncio.run(_run_async_flow(tracer, request_id))
    if mode == "federated":
        return asyncio.run(_run_federated_flow(tracer, request_id))
    return _run_sync_flow(tracer, request_id)


def _tool_plan(tool: str) -> tuple[float, bool]:
    """Return latency and whether the tool is immediately unavailable."""
    kind = faults.get(TOOL_FAULTS[tool], "none")
    if kind in {"latency", "timeout"}:
        return 3.0, False
    if kind == "error":
        return 0.0, True
    return TOOL_LATENCIES[tool], False


def _sync_tool(tool: str, tracer: Any, request_id: str) -> dict[str, Any]:
    """Run one synchronous tool with a per-call timeout."""
    latency, failed = _tool_plan(tool)
    elapsed = 0.0 if failed else min(latency, FLOW_TIMEOUT)
    clock.sleep(elapsed)
    status = "unavailable" if failed or latency > FLOW_TIMEOUT else "ok"
    tracer.record(request_id, "flow", "call", tool=tool, latency=elapsed, flow_mode="synchronous", status=status)
    return {"tool": tool, "status": status, "seconds": elapsed}


def _run_sync_flow(tracer: Any, request_id: str) -> dict[str, Any]:
    """Run order, inventory and carrier one after another."""
    started = clock.monotonic()
    calls = [_sync_tool(tool, tracer, request_id) for tool in TOOL_LATENCIES]
    return _tool_result("synchronous", clock.monotonic() - started, calls)


async def _async_delay(seconds: float) -> None:
    """Delay using real asyncio time, or no-op under virtual test time."""
    await asyncio.sleep(0 if clock.is_instant() else seconds)


async def _async_tool(tool: str) -> dict[str, Any]:
    """Run one asynchronous tool body."""
    latency, failed = _tool_plan(tool)
    if failed:
        raise RuntimeError(f"{tool} unavailable")
    await _async_delay(latency)
    return {"tool": tool, "status": "ok", "seconds": latency}


async def _guarded_tool(tool: str, tracer: Any, request_id: str) -> dict[str, Any]:
    """Wrap an async tool in asyncio.wait_for with a timeout."""
    planned, failed = _tool_plan(tool)
    try:
        if clock.is_instant() and planned > FLOW_TIMEOUT:
            raise asyncio.TimeoutError
        result = await asyncio.wait_for(_async_tool(tool), timeout=FLOW_TIMEOUT)
        elapsed = 0.0 if failed else result["seconds"]
    except (asyncio.TimeoutError, RuntimeError):
        elapsed = min(planned, FLOW_TIMEOUT)
        result = {"tool": tool, "status": "unavailable", "seconds": elapsed}
    tracer.record(request_id, "flow", "call", tool=tool, latency=elapsed, flow_mode="asynchronous",
                  status=result["status"])
    return result


async def _run_async_flow(tracer: Any, request_id: str) -> dict[str, Any]:
    """Run independent tool calls together."""
    calls = await asyncio.gather(*[_guarded_tool(tool, tracer, request_id) for tool in TOOL_LATENCIES])
    seconds = max((call["seconds"] for call in calls), default=0.0)
    if not clock.is_instant():
        seconds = max(seconds, 0.0)
    return _tool_result("asynchronous", seconds, calls)


def _region_nodes() -> list[RegionNode]:
    """Create three private region nodes."""
    carrier_down = faults.get("carrier_eta") in {"error", "timeout"}
    return [
        RegionNode("West", 0.5, [{"days_late": 0}, {"days_late": 2}, {"days_late": 4}]),
        RegionNode("Central", 0.7, [{"days_late": 1}, {"days_late": 0}, {"days_late": 3}]),
        RegionNode("East", 0.9, [{"days_late": 5}, {"days_late": 0}, {"days_late": 2}], carrier_down),
    ]


async def _ask_region(node: RegionNode, tracer: Any, request_id: str) -> dict[str, Any] | None:
    """Ask one regional node with the shared timeout."""
    try:
        if clock.is_instant() and node.down:
            raise asyncio.TimeoutError
        summary = await asyncio.wait_for(node.summarize(), timeout=FLOW_TIMEOUT)
        tracer.record(request_id, "flow", "region_summary", latency=node.latency, flow_mode="federated",
                      region=node.name, status="ok", rows_shared=0)
        return summary
    except (asyncio.TimeoutError, TimeoutError):
        tracer.record(request_id, "flow", "region_missing", latency=FLOW_TIMEOUT, flow_mode="federated",
                      region=node.name, status="missing", rows_shared=0)
        return None


async def _run_federated_flow(tracer: Any, request_id: str) -> dict[str, Any]:
    """Ask regional nodes concurrently and merge summaries without raw rows."""
    nodes = _region_nodes()
    answers = await asyncio.gather(*[_ask_region(node, tracer, request_id) for node in nodes])
    summaries = [answer for answer in answers if answer is not None]
    missing = [node.name for node, answer in zip(nodes, answers) if answer is None]
    seconds = max([node.latency for node, answer in zip(nodes, answers) if answer is not None] + ([FLOW_TIMEOUT] if missing else [0.0]))
    success = 100 * len(summaries) / len(nodes)
    return {"mode": "federated", "seconds": seconds, "calls": len(nodes), "tool_success": success,
            "rows_moved": 0, "partial": bool(missing), "complete": not missing,
            "missing": missing, "summaries": summaries}


def _tool_result(mode: str, seconds: float, calls: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a common tool-flow result."""
    ok = sum(call["status"] == "ok" for call in calls)
    return {"mode": mode, "seconds": seconds, "calls": len(calls), "tool_success": 100 * ok / len(calls),
            "rows_moved": len(calls), "partial": ok != len(calls), "complete": ok == len(calls), "tools": calls}
