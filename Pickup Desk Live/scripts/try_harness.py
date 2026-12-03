"""Try the harness by hand. Run: python scripts/try_harness.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from app.harness import Harness  # noqa: E402

h = Harness()
ask = {"order_id": "P-2002", "amount": 9.99, "reason": "late_fee", "key": "K1"}
calls = [
    ("lookup_order", {"order_id": "P-2002"}),
    ("issue_refund", ask),
    ("issue_refund", ask),
    ("issue_refund", {"order_id": "P-2003", "amount": 248.0, "reason": "missing_item", "key": "K2"}),
    ("delete_everything", {}),
]
for tool, args in calls:
    res = h.call(tool, args)
    print(f"{tool:18}", "ok " if res["ok"] else "NO ", "|", h.trace[-1]["note"] or "order found")
print("refunds made:", h.refunds)
