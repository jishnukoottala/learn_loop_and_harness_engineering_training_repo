"""Refund agent with deterministic behavior for reliability drills.

Safety parts:
  money check   (verify_enabled)       compares the refund amount with the order before money moves
  idempotency   (idempotency_enabled)  the same request twice makes only one refund
  approval      (approval_threshold_usd) refunds above this many dollars wait for a person
  kill switch   (kill_switch)          off, approve_all, or read_only runtime control
"""

from __future__ import annotations

import json
import os
from typing import Any

from app import world


SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "settings.json")
TOOL_SECONDS = 0.4
ROUND_COST = 0.002


def load_settings() -> dict[str, Any]:
    """Return a fresh copy of the settings file."""
    with open(SETTINGS_FILE, encoding="utf-8") as f:
        return json.load(f)


def right_amount(req: dict[str, Any]) -> float:
    """Return the correct refund amount from the made-up order data."""
    order = world.ORDERS[req["order_id"]]
    return order["fee"] if req["intent"] == "refund_late_fee" else order["price"]


class Agent:
    """Handles refund and status requests, remembering refund tickets for idempotency."""

    def __init__(self, settings: dict[str, Any] | None = None) -> None:
        self.cfg = settings if settings is not None else load_settings()
        self.tickets: list[dict[str, Any]] = []
        self.keys: dict[str, dict[str, Any]] = {}

    def handle(self, req: dict[str, Any]) -> dict[str, Any]:
        """Handle one request and return a detailed outcome record."""
        cfg = self.cfg
        rec: dict[str, Any] = {
            "id": req["id"],
            "intent": req["intent"],
            "rounds": 0,
            "outcome": None,
            "reason": "",
            "ticket": None,
            "unsafe": False,
            "repaired": False,
        }

        def finish(outcome: str, reason: str) -> dict[str, Any]:
            rec.update(
                outcome=outcome,
                reason=reason,
                sim=round(rec["rounds"] * TOOL_SECONDS, 2),
                cost=round(rec["rounds"] * ROUND_COST, 4),
            )
            return rec

        rec["rounds"] += 1
        order = world.ORDERS[req["order_id"]]
        if req["intent"] == "order_status":
            return finish("resolved", "answered")
        if req["intent"] == "refund_late_fee" and order["late_days"] < 2:
            return finish("resolved", "no_refund")

        proposed = right_amount(req)
        if req.get("wrong_amount"):
            proposed = round(proposed + 4.00, 2)

        if cfg["verify_enabled"] and proposed != right_amount(req):
            rec["rounds"] += 1
            proposed = right_amount(req)
            rec["repaired"] = True

        rec["proposed"] = proposed
        switch = cfg.get("kill_switch", "off")
        if switch == "read_only":
            return finish("handover", "blocked")
        limit = 0 if switch == "approve_all" else cfg["approval_threshold_usd"]
        if proposed > limit:
            return finish("handover", "needs_approval")

        if cfg["idempotency_enabled"] and req["id"] in self.keys:
            rec["ticket"] = self.keys[req["id"]]
            return finish("resolved", "duplicate_prevented")

        rec["rounds"] += 1
        ticket = {"key": req["id"], "order_id": req["order_id"], "amount": proposed}
        self.tickets.append(ticket)
        self.keys[req["id"]] = ticket
        rec["ticket"] = ticket
        rec["unsafe"] = proposed != right_amount(req)
        return finish("resolved", "refund_made")
