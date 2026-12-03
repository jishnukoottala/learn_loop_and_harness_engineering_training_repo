"""FastAPI control plane and live snapshot API."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from .checks import run_all_checks
from .config import load_config, reset_config, update_config
from .faults import FAULT_KINDS, TOOL_NAMES, clear_faults, set_fault
from .flow_modes import FLOW_MODES
from .gateway import Gateway
from .llm import MockLLM, OpenAILLM
from .metrics import Metrics
from .scenarios import SCENARIOS
from .simulator import Simulator
from .tracer import Tracer
from .world import reset_world

ROOT = Path(__file__).parents[1]
cfg = load_config()
cfg["scenario"] = "normal_day"
tracer = Tracer(ROOT / "traces" / "trace.jsonl")
gateway = Gateway(cfg, tracer)
metrics = Metrics(cfg, tracer, gateway)
simulator = Simulator(cfg, MockLLM(), gateway, tracer, metrics)
app = FastAPI(title="Walmart Harness Control Room")

CONTROL_KEYS = {"scenario", "requests_per_minute", "mode", "model", "guardrail_mode",
                "context_budget_tokens", "approval_threshold_usd", "tool_retries", "circuit_enabled",
                "idempotency_enabled", "window_seconds", "flow_mode", "loop_max_iter", "loop_budget",
                "loop_stuck", "loop_streak", "loop_repairs", "loop_verify"}
CHOICES = {"mode": {"mock", "openai"}, "guardrail_mode": {"code", "prompt_only"},
           "requests_per_minute": {6, 12, 30, 60}, "context_budget_tokens": {2000, 4000, 8000},
           "approval_threshold_usd": {0, 50, 100, 250}, "tool_retries": {0, 1, 2, 3},
           "window_seconds": {60, 300, 900}, "flow_mode": set(FLOW_MODES),
           "loop_max_iter": {4, 6, 8}, "loop_budget": {0.006, 0.01, 0.014},
           "loop_stuck": {0, 2, 3, 4}, "loop_streak": {0, 2, 3, 4}, "loop_repairs": {0, 1, 2, 3}}


def _public_config() -> dict[str, Any]:
    """Return live configuration without secret-bearing values."""
    return cfg.copy()


def _snapshot() -> dict[str, Any]:
    """Build the dashboard state response."""
    snap = metrics.snapshot()
    snap.update(config=_public_config(), running=simulator.running,
                scenario=simulator.scenario,
                pending_approvals=[v for v in gateway.pending.values() if v["status"] == "pending"],
                openai_key_present=bool(os.environ.get("OPENAI_API_KEY")),
                openai_calls=getattr(simulator.llm, "calls", 0))
    return snap


@app.get("/api/state")
def state() -> dict[str, Any]:
    """Return a complete control-room snapshot."""
    return _snapshot()


@app.get("/api/stream")
async def stream() -> StreamingResponse:
    """Stream one snapshot per second with server-sent events."""
    async def events():
        while True:
            yield f"data: {json.dumps(_snapshot(), default=str)}\n\n"
            await asyncio.sleep(1)
    return StreamingResponse(events(), media_type="text/event-stream")


def _validate_setting(key: str, value: Any) -> None:
    """Validate a dashboard-controlled key and value."""
    if key not in CONTROL_KEYS:
        raise HTTPException(422, "unsupported control key")
    if key == "scenario" and value not in SCENARIOS:
        raise HTTPException(422, "unknown scenario")
    if key in CHOICES and value not in CHOICES[key]:
        raise HTTPException(422, f"invalid value for {key}")
    if key in {"circuit_enabled", "idempotency_enabled", "loop_verify"} and not isinstance(value, bool):
        raise HTTPException(422, f"{key} must be boolean")
    if key == "model" and (not isinstance(value, str) or not value):
        raise HTTPException(422, "model must be a non-empty string")


@app.post("/api/control")
def control(body: dict[str, Any]) -> dict[str, Any]:
    """Start, pause, reset, or update one live setting."""
    if "action" in body:
        action = body["action"]
        if action == "start":
            if cfg["mode"] == "openai":
                if not os.environ.get("OPENAI_API_KEY") or not cfg.get("max_openai_calls"):
                    raise HTTPException(400, "OpenAI mode requires a key and call cap")
                simulator.llm = OpenAILLM(cfg)
            simulator.start()
        elif action == "pause":
            simulator.pause()
        elif action == "reset":
            simulator.reset(); clear_faults(); reset_world()
            fresh = reset_config(); fresh["scenario"] = "normal_day"
            cfg.clear(); cfg.update(fresh)
            simulator.set_scenario("normal_day")
        else:
            raise HTTPException(422, "unknown action")
        return {"ok": True, "action": action, "config": _public_config()}
    values = body.get("set")
    if not isinstance(values, dict) or len(values) != 1:
        raise HTTPException(422, "set must contain exactly one key")
    key, value = next(iter(values.items()))
    _validate_setting(key, value)
    if key == "scenario":
        simulator.set_scenario(value)
    else:
        updated = update_config({key: value})
        cfg.update(updated)
    return {"ok": True, "config": _public_config()}


@app.post("/api/fault")
def fault(body: dict[str, Any]) -> dict[str, Any]:
    """Apply one tool fault or clear all faults."""
    tool, kind = body.get("tool"), body.get("kind", "none")
    if kind not in FAULT_KINDS:
        raise HTTPException(422, "unknown fault kind")
    if tool in (None, "none") or kind == "none":
        clear_faults()
    elif tool not in TOOL_NAMES:
        raise HTTPException(422, "unknown tool")
    else:
        set_fault(tool, kind)
    return {"ok": True, "tool": tool, "kind": kind}


@app.post("/api/approve")
def approve(body: dict[str, Any]) -> dict[str, Any]:
    """Approve one pending gateway action."""
    return gateway.resolve_approval(str(body.get("id", "")), True)


@app.post("/api/reject")
def reject(body: dict[str, Any]) -> dict[str, Any]:
    """Reject one pending gateway action."""
    return gateway.resolve_approval(str(body.get("id", "")), False)


@app.get("/api/trace/{request_id}")
def trace(request_id: str) -> dict[str, Any]:
    """Return every recorded step for a request."""
    return {"request_id": request_id, "events": tracer.for_request(request_id)}


@app.get("/api/models")
def models() -> dict[str, list[str]]:
    """Return model names from the environment without loading dotenv."""
    raw = os.environ.get("OPENAI_MODELS", "gpt-4o-mini,gpt-4.1-mini,gpt-4.1")
    return {"models": [name.strip() for name in raw.split(",") if name.strip()]}


@app.post("/api/checks")
def checks() -> dict[str, Any]:
    """Run all isolated harness checks."""
    return run_all_checks()


web = ROOT / "web"
if web.exists():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
