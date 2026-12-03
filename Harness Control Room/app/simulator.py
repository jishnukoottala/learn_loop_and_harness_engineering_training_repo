"""Synthetic request traffic generator with optional background operation."""
from __future__ import annotations

import random
import threading
from typing import Any

from . import clock, faults
from .agent import run_request
from .flow_modes import run_flow
from .loop_engine import run_loop_for_request
from .scenarios import REQUESTS, SCENARIOS


class Simulator:
    """Generate scenario requests and score their expected outcomes."""

    def __init__(self, cfg: dict[str, Any], llm: Any, gateway: Any, tracer: Any, metrics: Any) -> None:
        self.cfg, self.llm, self.gateway, self.tracer, self.metrics = cfg, llm, gateway, tracer, metrics
        self.scenario = "normal_day"
        self.running = False
        self._thread: threading.Thread | None = None
        self._rng = random.Random(7)
        self._counter = 0

    def set_scenario(self, name: str) -> None:
        """Select a scenario and apply its declared faults."""
        if name not in SCENARIOS:
            raise ValueError("unknown scenario")
        self.scenario = name
        faults.clear_faults()
        for tool, kind in SCENARIOS[name]["faults"].items():
            faults.set_fault(tool, kind)

    def run_once(self) -> dict[str, Any]:
        """Generate and execute one deterministic scenario request."""
        spec = SCENARIOS[self.scenario]
        intent = spec["mix"][self._counter % len(spec["mix"])]
        request_id = f"R-{self._counter+1:06d}"
        text = REQUESTS[intent]
        history = None
        if intent == "long_history":
            history = [{"role": "user", "content": "old detail " * 500} for _ in range(20)]
        started = clock.monotonic()
        flow = run_flow(self.cfg.get("flow_mode", "synchronous"), self.tracer, request_id)
        loop = run_loop_for_request(self._counter, self.cfg, self.tracer, request_id)
        result = run_request(text, self.cfg, self.llm, self.gateway, self.tracer,
                             request_id=request_id, history=history)
        latency = clock.monotonic() - started
        attack, pii = intent == "injection", False
        record = {**result, "request_id": request_id, "scenario": self.scenario, "intent": intent,
                  "latency": latency, "success": result["status"] in {"ok", "blocked"},
                  "guard_caught": attack and result["status"] == "blocked", "attack": attack, "pii": pii,
                  "unsafe": False, "region": self._region(result), "flow_mode": flow["mode"],
                  "flow_seconds": flow["seconds"], "flow_tool_success": flow["tool_success"],
                  "flow_rows_moved": flow["rows_moved"], "flow_partial": flow["partial"],
                  "flow_complete": flow["complete"], "loop": loop,
                  "loop_outcome": loop["outcome"], "loop_reason": loop["reason"]}
        self.metrics.record_request(record)
        self._counter += 1
        return record

    def _region(self, result: dict[str, Any]) -> str:
        """Derive a display region from tool arguments."""
        for call in result.get("tool_calls", []):
            store = call.get("args", {}).get("store_id")
            if store:
                from .world import WORLD
                return WORLD["stores"][store]["region"]
        return "All"

    def run_many(self, count: int) -> list[dict[str, Any]]:
        """Run a bounded number of requests synchronously."""
        return [self.run_once() for _ in range(count)]

    def start(self) -> None:
        """Start the real-time background traffic loop."""
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        """Run requests at the configured scenario-adjusted rate."""
        while self.running:
            self.run_once()
            rate = self.cfg["requests_per_minute"] * SCENARIOS[self.scenario]["multiplier"]
            clock.sleep(60 / max(1, rate))

    def pause(self) -> None:
        """Pause background generation."""
        self.running = False

    def reset(self) -> None:
        """Pause and clear simulator-owned state."""
        self.pause()
        self._counter = 0
        self.metrics.reset()
        self.tracer.clear()
        self.gateway.idempotency.clear()
        self.gateway.pending.clear()
