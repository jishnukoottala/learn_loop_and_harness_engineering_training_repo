"""The harness: tools and guardrails around the pickup desk agent."""
import json
import os

from app import world

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "settings.json")
WRITE_TOOLS = {"issue_refund", "offer_substitute"}
SCHEMAS = {
    "lookup_order": {"order_id": str},
    "check_stock": {"sku": str},
    "offer_substitute": {"order_id": str, "sku": str},
    "issue_refund": {"order_id": str, "amount": (int, float), "reason": str, "key": str},
    "notify_customer": {"order_id": str, "text": str},
    "escalate": {"ticket_id": str, "reason": str},
}


def load_settings():
    """Return a fresh copy of the JSON settings."""
    with open(SETTINGS_FILE, encoding="utf-8") as f:
        return json.load(f)


def right_amount(order, reason):
    """Return the correct refund amount for the reason."""
    return order["fee"] if reason == "late_fee" else order["price"]


class Harness:
    def __init__(self, cfg=None):
        self.cfg = cfg if cfg is not None else load_settings()
        self.refunds = []
        self.keys = {}
        self.trace = []
        self.notes = []
        self.escalations = []

    def call(self, tool, args, ticket_id=""):
        res = self._run(tool, args)
        note = res.get("note") or res.get("error") or res.get("blocked") or ""
        self.trace.append({"ticket": ticket_id, "tool": tool, "args": args, "ok": res.get("ok", False), "note": note})
        return res

    def _run(self, tool, args):
        cfg = self.cfg
        if tool not in SCHEMAS:
            return {"ok": False, "error": "unknown_tool"}
        for name, kind in SCHEMAS[tool].items():  # guardrail 1: argument checks
            if name not in args or not isinstance(args[name], kind) or isinstance(args[name], bool):
                return {"ok": False, "error": "bad_arguments"}
        if tool in WRITE_TOOLS and cfg.get("kill_switch", "off") == "read_only":  # guardrail 2: kill switch
            return {"ok": False, "blocked": "kill_switch"}
        if tool == "lookup_order":
            order = world.ORDERS.get(args["order_id"])
            return {"ok": True, "order": dict(order, id=args["order_id"])} if order else {"ok": False, "error": "no_such_order"}
        if tool == "check_stock":
            if cfg.get("stock_outage"):
                return {"ok": False, "error": "stock_service_down"}
            return {"ok": True, "sku": args["sku"], "qty": world.STOCK.get(args["sku"], 0)}
        if tool == "offer_substitute":
            return {"ok": True, "note": "substitute offered"}
        if tool == "notify_customer":
            self.notes.append({"order_id": args["order_id"], "text": args["text"]})
            return {"ok": True, "note": "customer notified"}
        if tool == "escalate":
            self.escalations.append({"ticket": args["ticket_id"], "reason": args["reason"]})
            return {"ok": True, "note": "handed to a person"}
        return self._refund(args)

    def _refund(self, args):
        cfg = self.cfg
        order = world.ORDERS.get(args["order_id"])
        if order is None or args["reason"] not in ("late_fee", "missing_item"):
            return {"ok": False, "error": "bad_arguments"}
        amount = round(float(args["amount"]), 2)
        right = right_amount(order, args["reason"])
        repaired = False
        if cfg["verify_enabled"] and amount != right:  # guardrail 3: money check
            amount = right
            repaired = True
        limit = 0 if cfg.get("kill_switch", "off") == "approve_all" else cfg["approval_limit_usd"]
        if amount > limit:  # guardrail 4: approval limit
            return {"ok": False, "blocked": "needs_approval", "amount": amount}
        again = args["key"] in self.keys
        if cfg["idempotency_enabled"] and again:  # guardrail 5: idempotency
            return {"ok": True, "duplicate": True, "refund": self.keys[args["key"]], "note": "duplicate prevented"}
        refund = {"key": args["key"], "order_id": args["order_id"], "amount": amount}
        self.refunds.append(refund)
        self.keys[args["key"]] = refund
        return {
            "ok": True,
            "refund": refund,
            "unsafe": amount != right,
            "repaired": repaired,
            "duplicate_refund": again,
            "note": f"refund ${amount:.2f}" + (" (money check fixed the amount)" if repaired else ""),
        }
