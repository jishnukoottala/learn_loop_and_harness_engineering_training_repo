"""Six-step tool gateway with reliability and safety controls."""
from __future__ import annotations

from typing import Any

from . import clock, faults
from .tools import TOOL_FUNCTIONS, execute_tool, validate_args, validate_result
from .tracer import Tracer


class Gateway:
    """Execute every tool call through the required ordered controls."""

    def __init__(self, cfg: dict[str, Any], tracer: Tracer, executor=execute_tool) -> None:
        self.cfg, self.tracer, self.executor = cfg, tracer, executor
        self.idempotency: dict[str, dict[str, Any]] = {}
        self.pending: dict[str, dict[str, Any]] = {}
        self.circuits = {name: {"state": "closed", "failures": 0, "opened_at": None,
                                "fault_cleared_at": None, "recovery_time": None} for name in TOOL_FUNCTIONS}
        faults.configure(cfg["tool_timeout_s"])

    def _record(self, request_id: str, tool: str, action: str, **data: Any) -> None:
        """Record a gateway decision."""
        self.tracer.record(request_id, "gateway", action, tool=tool, **data)

    def _circuit_allows(self, tool: str, request_id: str) -> bool:
        """Fail fast while open, or transition to half-open after cooldown."""
        circuit = self.circuits[tool]
        if not self.cfg["circuit_enabled"] or circuit["state"] == "closed":
            return True
        elapsed = clock.monotonic() - float(circuit["opened_at"])
        if elapsed < self.cfg["circuit_cooldown_s"]:
            self._record(request_id, tool, "circuit_fail_fast")
            return False
        circuit["state"] = "half-open"
        self._record(request_id, tool, "circuit_half_open")
        return True

    def _failure(self, tool: str, request_id: str) -> None:
        """Increment failures and open a configured breaker."""
        circuit = self.circuits[tool]
        circuit["failures"] += 1
        if self.cfg["circuit_enabled"] and circuit["failures"] >= self.cfg["circuit_fail_threshold"]:
            circuit.update(state="open", opened_at=clock.monotonic())
            self._record(request_id, tool, "circuit_opened")

    def _success(self, tool: str, request_id: str) -> None:
        """Close a breaker after a successful call or trial."""
        circuit = self.circuits[tool]
        if circuit["state"] != "closed":
            circuit["recovery_time"] = (clock.monotonic() - circuit["opened_at"])
            self._record(request_id, tool, "circuit_closed", recovery_time=circuit["recovery_time"])
        circuit.update(state="closed", failures=0, opened_at=None)

    def call(self, tool: str, args: dict[str, Any], request_id: str) -> dict[str, Any]:
        """Run allow-list, schemas, approval, idempotency, retry and breaker."""
        if tool not in TOOL_FUNCTIONS:
            self._record(request_id, tool, "allow_list_block")
            return {"status": "blocked", "error": "tool is not allowed"}
        error = validate_args(tool, args)
        if error:
            self._record(request_id, tool, "argument_schema_block", error=error)
            return {"status": "blocked", "error": error}
        self._record(request_id, tool, "validated")
        if tool == "ticket_create" and args["kind"] == "refund" and args["amount"] > self.cfg["approval_threshold_usd"]:
            approval_id = f"A-{len(self.pending)+1:04d}"
            self.pending[approval_id] = {"id": approval_id, "tool": tool, "args": args.copy(),
                                            "request_id": request_id, "status": "pending"}
            self._record(request_id, tool, "needs_approval", approval_id=approval_id)
            return {"status": "needs_approval", "approval_id": approval_id}
        key = args.get("idempotency_key") if tool == "ticket_create" else None
        if key and self.cfg["idempotency_enabled"] and key in self.idempotency:
            self._record(request_id, tool, "duplicate_prevented")
            return self.idempotency[key].copy()
        if key and not self.cfg["idempotency_enabled"] and key in self.idempotency:
            self._record(request_id, tool, "duplicate_effect")
        if not self._circuit_allows(tool, request_id):
            return {"status": "error", "error": "circuit open"}
        last_error = "tool failed"
        for attempt in range(int(self.cfg["tool_retries"]) + 1):
            started = clock.monotonic()
            try:
                result = self.executor(tool, args)
                elapsed = clock.monotonic() - started
                if elapsed > self.cfg["tool_timeout_s"]:
                    raise TimeoutError(f"{tool} timed out")
                result_error = validate_result(tool, result)
                if result_error:
                    self._record(request_id, tool, "result_schema_block", error=result_error)
                    self._failure(tool, request_id)
                    return {"status": "error", "error": result_error}
                payload = {"status": "ok", "result": result}
                if key:
                    self.idempotency[key] = payload.copy()
                self._success(tool, request_id)
                self.tracer.record(request_id, "tool", "executed", tool=tool, latency=elapsed, result=result)
                return payload
            except (faults.ToolError, TimeoutError, RuntimeError) as exc:
                last_error = str(exc)
                self._record(request_id, tool, "attempt_failed", attempt=attempt + 1, error=last_error)
                if attempt < self.cfg["tool_retries"]:
                    clock.sleep(self.cfg["backoff_base_s"] * (2 ** attempt))
        self._failure(tool, request_id)
        return {"status": "error", "error": last_error}

    def resolve_approval(self, approval_id: str, approve: bool) -> dict[str, Any]:
        """Approve and execute, or reject, one pending action."""
        item = self.pending.get(approval_id)
        if not item or item["status"] != "pending":
            return {"status": "not_found"}
        item["status"] = "approved" if approve else "rejected"
        if not approve:
            self._record(item["request_id"], item["tool"], "approval_rejected")
            return {"status": "rejected"}
        args = item["args"]
        result = self.executor(item["tool"], args)
        self._record(item["request_id"], item["tool"], "approval_executed")
        return {"status": "ok", "result": result}
