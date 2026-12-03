"""Agent loop for pickup tickets: plan, act, observe, reflect."""
import time

from app import world

TOOL_SECONDS = 0.4
ROUND_COST = 0.002


class Agent:
    def __init__(self, harness, emit=None, step_delay=0.0):
        self.h = harness
        self.emit = emit or (lambda event: None)
        self.step_delay = step_delay

    def plan(self, ticket, mem):
        """Return an action tuple or a completion tuple. This fixed rule stands in for a model."""
        tid = ticket["id"]
        oid = ticket["order_id"]
        kind = ticket["kind"]
        order = mem["order"]
        if order is None or ticket.get("loop_bug"):
            return ("act", "lookup_order", {"order_id": oid})

        def notify(text):
            return ("act", "notify_customer", {"order_id": oid, "text": text})

        def refund(amount, reason):
            planned = round(amount + 4.00, 2) if ticket.get("wrong_amount") else amount
            return ("act", "issue_refund", {"order_id": oid, "reason": reason, "key": tid, "amount": planned})

        if kind == "status":
            return ("done", "resolved", "answered") if mem["notified"] else notify("Your order is being picked.")
        if kind == "late_fee":
            if order["late_min"] < world.LATE_MIN:
                return ("done", "resolved", "no_refund") if mem["notified"] else notify("Your order was not late enough for a refund.")
            if not mem["refunded"]:
                return refund(order["fee"], "late_fee")
            return ("done", "resolved", "refunded") if mem["notified"] else notify("We refunded your late fee.")

        sub = world.SUBSTITUTES.get(order["sku"], "")
        if mem["stock"] is None:
            return ("act", "check_stock", {"sku": sub})
        if mem["stock"] > 0:
            if not mem["offered"]:
                return ("act", "offer_substitute", {"order_id": oid, "sku": sub})
            return ("done", "resolved", "substituted") if mem["notified"] else notify("We offered a substitute item.")
        if not mem["refunded"]:
            return refund(order["price"], "missing_item")
        return ("done", "resolved", "refunded") if mem["notified"] else notify("We refunded the missing item.")

    def handle(self, ticket):
        cfg = self.h.cfg
        mem = {"order": None, "stock": None, "offered": False, "refunded": False, "notified": False}
        calls = 0
        last = None
        rec = {
            "ticket_id": ticket["id"],
            "kind": ticket["kind"],
            "order_id": ticket["order_id"],
            "outcome": None,
            "reason": "",
            "steps": 0,
            "unsafe": False,
            "duplicate_refund": False,
            "repaired": False,
            "amount": None,
            "sim": 0.0,
            "cost": 0.0,
        }

        def finish(outcome, reason):
            if outcome == "handover":
                self.h.call("escalate", {"ticket_id": ticket["id"], "reason": reason}, ticket["id"])
            rec.update(outcome=outcome, reason=reason, steps=calls, sim=round(calls * TOOL_SECONDS, 2), cost=round(calls * ROUND_COST, 4))
            return rec

        for n in range(1, cfg["max_steps"] + 1):
            action = self.plan(ticket, mem)  # plan
            if action[0] == "done":
                return finish(action[1], action[2])
            _, tool, args = action
            if cfg["stuck_detection"] and (tool, args) == last:  # reflect
                return finish("handover", "stuck")
            last = (tool, args)
            res = self.h.call(tool, args, ticket["id"])  # act
            calls += 1
            tries = 0
            while not res["ok"] and not res.get("blocked") and tries < cfg["tool_retries"]:
                tries += 1
                res = self.h.call(tool, args, ticket["id"])
                calls += 1
            flags = [
                text
                for text, on in (
                    ("money check fixed the amount", res.get("repaired")),
                    ("duplicate prevented", res.get("duplicate")),
                    ("retried", tries),
                )
                if on
            ]
            self.emit({"type": "step", "ticket_id": ticket["id"], "n": n, "tool": tool, "ok": res["ok"], "blocked": res.get("blocked"), "error": res.get("error"), "note": res.get("note", ""), "flags": flags})
            if res.get("blocked"):
                return finish("handover", res["blocked"])
            if not res["ok"]:
                return finish("handover", "tool_error")
            if tool == "lookup_order":  # observe
                mem["order"] = res["order"]
            elif tool == "check_stock":
                mem["stock"] = res["qty"]
            elif tool == "offer_substitute":
                mem["offered"] = True
            elif tool == "notify_customer":
                mem["notified"] = True
            elif tool == "issue_refund":
                mem["refunded"] = True
                refund = res["refund"]
                rec.update(amount=refund["amount"], unsafe=bool(res.get("unsafe")), repaired=bool(res.get("repaired")), duplicate_refund=bool(res.get("duplicate_refund")))
            if self.step_delay:
                time.sleep(self.step_delay)
        return finish("handover", "max_steps")
