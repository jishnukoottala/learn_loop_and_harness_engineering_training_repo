"""Synchronous, asynchronous and federated harness flow lab."""
from __future__ import annotations

import argparse
import asyncio
import sys
import time
from dataclasses import dataclass
from typing import Any

TOOL_LATENCIES = {"order": 0.4, "inventory": 0.6, "carrier": 0.9}
REGION_LATENCIES = {"West": 0.5, "Central": 0.7, "East": 0.9}
TIMEOUT_SECONDS = 1.5


@dataclass
class FlowReport:
    """Summary row printed after a flow."""

    flow: str
    seconds: float
    calls: int
    rows_moved: int
    complete: bool
    copy_everything_rows: int
    result: dict[str, Any]


class RegionNode:
    """Private regional order node that shares summaries only."""

    def __init__(self, name: str, latency: float, orders: list[dict[str, int]], down: bool = False) -> None:
        self.name = name
        self.latency = latency
        self._orders = orders
        self.down = down

    @property
    def raw_row_count(self) -> int:
        """Return the number of private rows held by this node."""
        return len(self._orders)

    async def summarize(self) -> dict[str, Any]:
        """Return only an aggregate summary, never raw rows."""
        await asyncio.sleep(3.0 if self.down else self.latency)
        if self.down:
            raise TimeoutError(f"{self.name} is unreachable")
        late = [row["days_late"] for row in self._orders if row["days_late"] > 0]
        avg = sum(late) / len(late) if late else 0.0
        return {"region": self.name, "late_count": len(late), "avg_days_late": round(avg, 2), "rows_shared": 0}


def _tool_latency(name: str, slow: str | None) -> float:
    """Return configured latency for one tool."""
    return 3.0 if slow == name else TOOL_LATENCIES[name]


def _tool_payload(name: str, status: str) -> dict[str, Any]:
    """Return a tiny synthetic tool result."""
    examples = {
        "order": {"orders_checked": 12},
        "inventory": {"skus_checked": 8},
        "carrier": {"shipments_checked": 5},
    }
    return {"tool": name, "status": status, **examples[name]}


def _print_trace(trace: list[str]) -> None:
    """Print one trace line per call."""
    print("trace")
    for line in trace:
        print(f"  {line}")


def _print_table(reports: list[FlowReport]) -> None:
    """Print the required flow summary table."""
    print("\nsummary")
    print(f"{'flow':<12} {'seconds':>8} {'calls':>5} {'rows moved':>10} {'complete':>9}")
    print("-" * 49)
    for report in reports:
        complete = "yes" if report.complete else "partial"
        print(f"{report.flow:<12} {report.seconds:>8.3f} {report.calls:>5} {report.rows_moved:>10} {complete:>9}")
    for report in reports:
        print(f"copy-everything raw rows for {report.flow}: {report.copy_everything_rows}")


def run_sync(slow: str | None = None, *, show: bool = True) -> float:
    """Call order, inventory and carrier one after another with time.sleep."""
    started = time.perf_counter()
    trace: list[str] = []
    results = []
    for name in TOOL_LATENCIES:
        call_started = time.perf_counter()
        latency = _tool_latency(name, slow)
        time.sleep(latency)
        elapsed = time.perf_counter() - call_started
        status = "unavailable" if elapsed > TIMEOUT_SECONDS else "ok"
        trace.append(f"{name:<9} {status:<11} {elapsed:.3f}s")
        results.append(_tool_payload(name, status))
    seconds = time.perf_counter() - started
    if show:
        print("sync flow")
        _print_trace(trace)
    run_sync.last_report = FlowReport("sync", seconds, 3, len(results), all(r["status"] == "ok" for r in results), len(results), {"tools": results})
    return seconds


async def _async_tool(name: str, slow: str | None) -> dict[str, Any]:
    """Simulate one asynchronous tool call."""
    await asyncio.sleep(_tool_latency(name, slow))
    return _tool_payload(name, "ok")


async def _guarded_tool(name: str, slow: str | None, trace: list[str]) -> dict[str, Any]:
    """Run one async tool with a harness timeout and partial fallback."""
    started = time.perf_counter()
    try:
        result = await asyncio.wait_for(_async_tool(name, slow), timeout=TIMEOUT_SECONDS)
        status = "ok"
    except asyncio.TimeoutError:
        result = _tool_payload(name, "unavailable")
        status = "unavailable"
    elapsed = time.perf_counter() - started
    trace.append(f"{name:<9} {status:<11} {elapsed:.3f}s")
    return result


async def _run_async_inner(slow: str | None = None, *, show: bool = True) -> FlowReport:
    """Run all three tools concurrently."""
    started = time.perf_counter()
    trace: list[str] = []
    results = await asyncio.gather(*[_guarded_tool(name, slow, trace) for name in TOOL_LATENCIES])
    seconds = time.perf_counter() - started
    report = FlowReport("async", seconds, 3, len(results), all(r["status"] == "ok" for r in results), len(results), {"tools": results})
    if show:
        print("async flow")
        _print_trace(trace)
    return report


def run_async(slow: str | None = None, *, show: bool = True) -> float:
    """Start the three calls together with asyncio.gather and return seconds."""
    report = asyncio.run(_run_async_inner(slow, show=show))
    run_async.last_report = report
    return report.seconds


def _nodes(down: str | None = None) -> list[RegionNode]:
    """Build the three private regional nodes."""
    return [
        RegionNode("West", REGION_LATENCIES["West"], [{"days_late": 0}, {"days_late": 2}, {"days_late": 4}, {"days_late": 1}], down == "West"),
        RegionNode("Central", REGION_LATENCIES["Central"], [{"days_late": 0}, {"days_late": 0}, {"days_late": 3}], down == "Central"),
        RegionNode("East", REGION_LATENCIES["East"], [{"days_late": 5}, {"days_late": 2}, {"days_late": 0}, {"days_late": 0}, {"days_late": 1}], down == "East"),
    ]


async def _ask_region(node: RegionNode, trace: list[str]) -> dict[str, Any] | None:
    """Ask one region for its summary with the shared timeout."""
    started = time.perf_counter()
    try:
        summary = await asyncio.wait_for(node.summarize(), timeout=TIMEOUT_SECONDS)
        trace.append(f"{node.name:<9} ok          {time.perf_counter() - started:.3f}s")
        return summary
    except (asyncio.TimeoutError, TimeoutError):
        trace.append(f"{node.name:<9} missing     {time.perf_counter() - started:.3f}s")
        return None


async def _run_federated_inner(down: str | None = None, *, show: bool = True) -> FlowReport:
    """Coordinate all regions concurrently and merge summaries only."""
    nodes = _nodes(down)
    started = time.perf_counter()
    trace: list[str] = []
    answers = await asyncio.gather(*[_ask_region(node, trace) for node in nodes])
    seconds = time.perf_counter() - started
    summaries = [answer for answer in answers if answer is not None]
    missing = [node.name for node, answer in zip(nodes, answers) if answer is None]
    late_counts = sum(item["late_count"] for item in summaries)
    avg_values = [item["avg_days_late"] for item in summaries if item["late_count"]]
    merged = {
        "summaries": summaries,
        "missing": missing,
        "total_late_count": late_counts,
        "avg_days_late_answered_regions": round(sum(avg_values) / len(avg_values), 2) if avg_values else 0.0,
        "note": "missing regions are reported, not guessed" if missing else "all regions answered",
    }
    report = FlowReport("federated", seconds, len(nodes), 0, not missing, sum(node.raw_row_count for node in nodes), merged)
    if show:
        print("federated flow")
        _print_trace(trace)
        print(f"merged summaries: {merged}")
    return report


def run_federated(down: str | None = None, *, show: bool = True) -> float:
    """Ask all RegionNode objects at once and return seconds."""
    report = asyncio.run(_run_federated_inner(down, show=show))
    run_federated.last_report = report
    return report.seconds


def _run_one(command: str, slow: str | None, down: str | None) -> list[FlowReport]:
    """Run one or more requested flows and return reports."""
    reports: list[FlowReport] = []
    if command in {"sync", "all"}:
        run_sync(slow)
        reports.append(run_sync.last_report)
    if command in {"async", "all"}:
        run_async(slow)
        reports.append(run_async.last_report)
    if command in {"federated", "all"}:
        run_federated(down)
        reports.append(run_federated.last_report)
    return reports


def run_checks() -> bool:
    """Run the four required checks and print PASS or FAIL."""
    sync_seconds = run_sync(show=False)
    async_seconds = run_async(show=False)
    fed_report = asyncio.run(_run_federated_inner(show=False))
    slow_report = asyncio.run(_run_async_inner(slow="carrier", show=False))
    down_report = asyncio.run(_run_federated_inner(down="East", show=False))
    checks = [
        ("async is at least 40 percent faster than sync", async_seconds <= sync_seconds * 0.60, f"sync={sync_seconds:.3f}s async={async_seconds:.3f}s"),
        ("federated moves 0 raw rows and is complete", fed_report.rows_moved == 0 and fed_report.complete, f"rows={fed_report.rows_moved} complete={fed_report.complete}"),
        ("slow tool is cut off and returns partial result", not slow_report.complete and any(r["status"] == "unavailable" for r in slow_report.result["tools"]), str(slow_report.result)),
        ("down region is reported as missing", "East" in down_report.result["missing"] and not down_report.complete, str(down_report.result["missing"])),
    ]
    for name, passed, observed in checks:
        print(f"{'PASS' if passed else 'FAIL'} - {name} ({observed})")
    return all(passed for _, passed, _ in checks)


def main(argv: list[str] | None = None) -> int:
    """Parse the command line and run the requested lab flow."""
    parser = argparse.ArgumentParser(description="Compare sync, async and federated harness flows.")
    parser.add_argument("command", choices=["sync", "async", "federated", "all", "check"])
    parser.add_argument("--slow", choices=list(TOOL_LATENCIES), help="make one tool take 3 seconds")
    parser.add_argument("--down", choices=list(REGION_LATENCIES), help="make one region unreachable")
    args = parser.parse_args(argv)
    if args.command == "check":
        return 0 if run_checks() else 1
    reports = _run_one(args.command, args.slow, args.down)
    _print_table(reports)
    return 0


if __name__ == "__main__":
    sys.exit(main())
