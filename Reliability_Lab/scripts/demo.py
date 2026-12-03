"""Watch the agent handle three requests. Run: python scripts/demo.py"""

from __future__ import annotations

import os
import sys


sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from app.agent import Agent  # noqa: E402


agent = Agent()
requests = [
    {"id": "D1", "intent": "order_status", "order_id": "O-1002", "wrong_amount": False},
    {"id": "D2", "intent": "refund_late_fee", "order_id": "O-1002", "wrong_amount": False},
    {"id": "D3", "intent": "refund_damaged", "order_id": "O-1004", "wrong_amount": False},
]
for req in requests:
    rec = agent.handle(req)
    print(
        req["intent"].ljust(16),
        req["order_id"],
        "->",
        rec["outcome"],
        "/",
        rec["reason"],
        "| rounds",
        rec["rounds"],
        "| cost $",
        rec["cost"],
    )
print("refund tickets made:", agent.tickets)
