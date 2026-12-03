"""Watch the agent loop on four tickets. Run: python scripts/try_agent.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from app.agent import Agent  # noqa: E402
from app.harness import Harness  # noqa: E402


def show(event):
    status = "ok" if event["ok"] else "STOPPED: " + str(event["blocked"] or event["error"])
    print(f"   step {event['n']}: {event['tool']:16}", status, event["flags"] or "")


agent = Agent(Harness(), emit=show)
tickets = [
    {"id": "Y1", "kind": "late_fee", "order_id": "P-2002", "wrong_amount": True, "loop_bug": False},
    {"id": "Y2", "kind": "missing_item", "order_id": "P-2001", "wrong_amount": False, "loop_bug": False},
    {"id": "Y3", "kind": "missing_item", "order_id": "P-2003", "wrong_amount": False, "loop_bug": False},
    {"id": "Y4", "kind": "status", "order_id": "P-2001", "wrong_amount": False, "loop_bug": True},
]
for ticket in tickets:
    print(ticket["id"], ticket["kind"], ticket["order_id"])
    rec = agent.handle(ticket)
    print("   ->", rec["outcome"], "/", rec["reason"], "| calls", rec["steps"])
