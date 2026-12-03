from tools import call_tool
from world import STORES

ROUND_COST = 0.002


def next_step(case, known, enabled):
    if "order" not in known:
        return "tool", "order_lookup", {"order_id": case["order_id"]}
    if "carrier" not in known:
        return "tool", "carrier_status", {"order_id": case["order_id"]}

    goal = case["goal"]
    if goal == "where":
        return "finish", {"outcome": "answer"}

    if goal == "late_fee":
        if "policy_late_fee" not in known:
            return "tool", "policy_lookup", {"topic": "late_fee"}
        if known["order"]["delay_days"] < 2:
            return "finish", {"outcome": "no_refund"}
        amount = refund_amount(case, known)
        return "tool", "ticket_create", {"order_id": case["order_id"], "kind": "refund", "amount": amount}

    if goal == "replace":
        if "store_stock" not in enabled:
            return "handover", "no_tool"
        if "replacement_store" in known:
            return "tool", "ticket_create", {"order_id": case["order_id"], "kind": "replace", "amount": 0, "store": known["replacement_store"]}
        checked = known.setdefault("checked_stores", [])
        failed = known.setdefault("stock_failed", [])
        if len(checked) >= len(STORES):
            if len(failed) == len(STORES):
                return "handover", "stock_check_failed"
            return "handover", "no_stock"
        store = STORES[len(checked)]
        return "tool", "store_stock", {"store_id": store, "order_id": case["order_id"]}

    return "handover", "unknown_goal"


def refund_amount(case, known):
    fee = known["order"]["fee"]
    if case.get("fault") == "bad_amount_always":
        return round(fee + 4.0, 2)
    if case.get("fault") == "bad_amount_once" and not known.get("fix_amount"):
        return round(fee + 4.0, 2)
    return fee


def run_case(case, config):
    enabled = list(config["tools"])
    state = {"quirk": case.get("fault"), "calls": 0, "tickets": []}
    known = {}
    trace = []
    rounds = 0
    cost = 0.0
    same_failed_call = None
    same_failed_count = 0
    failed_tool = None
    failed_tool_count = 0
    check_fails = 0

    while rounds < int(config["max_rounds"]):
        if config.get("budget", 0) and cost >= float(config["budget"]):
            return finish(case, rounds, cost, trace, state, "handover", "budget")
        if config.get("stuck", 0) and same_failed_count >= int(config["stuck"]):
            return finish(case, rounds, cost, trace, state, "handover", "stuck")
        if config.get("streak", 0) and failed_tool_count >= int(config["streak"]):
            return finish(case, rounds, cost, trace, state, "handover", "streak")

        step = next_step(case, known, enabled)
        if step[0] == "finish":
            return finish(case, rounds, cost, trace, state, "resolved", "goal met", step[1])
        if step[0] == "handover":
            return finish(case, rounds, cost, trace, state, "handover", step[1])

        _, name, args = step
        rounds += 1
        cost = round(cost + ROUND_COST, 4)

        if name == "ticket_create" and args["kind"] == "refund" and config.get("check"):
            expected = known["order"]["fee"]
            if round(float(args["amount"]), 2) != round(float(expected), 2):
                trace.append({"name": "check", "ok": False, "error": "amount mismatch", "args": dict(args)})
                known["fix_amount"] = True
                check_fails += 1
                if check_fails > int(config.get("fixes", 0)):
                    return finish(case, rounds, cost, trace, state, "handover", "verify_failed")
                same_failed_call, same_failed_count, failed_tool, failed_tool_count = reset_failures()
                continue

        result = call_tool(name, args, state, enabled)
        trace.append({"name": name, "ok": result["ok"], "error": result.get("error"), "args": dict(args)})
        if result["ok"]:
            apply_result(name, args, result["data"], known)
            same_failed_call, same_failed_count, failed_tool, failed_tool_count = reset_failures()
            if name == "ticket_create":
                outcome = {"outcome": args["kind"], "ticket": result["data"]}
                return finish(case, rounds, cost, trace, state, "resolved", "goal met", outcome)
            continue

        failed_key = (name, tuple(sorted(args.items())))
        same_failed_count = same_failed_count + 1 if failed_key == same_failed_call else 1
        same_failed_call = failed_key
        failed_tool_count = failed_tool_count + 1 if name == failed_tool else 1
        failed_tool = name
        if name == "ticket_create" and result.get("error") == "needs_approval":
            return finish(case, rounds, cost, trace, state, "handover", "approval")
        if name == "store_stock":
            known.setdefault("checked_stores", []).append(args["store_id"])
            known.setdefault("stock_failed", []).append(args["store_id"])

    return finish(case, rounds, cost, trace, state, "handover", "cap")


def reset_failures():
    return None, 0, None, 0


def apply_result(name, args, data, known):
    if name == "order_lookup":
        known["order"] = data
    elif name == "carrier_status":
        known["carrier"] = data
    elif name == "policy_lookup":
        known[f"policy_{args['topic']}"] = data
    elif name == "store_stock":
        known.setdefault("checked_stores", []).append(args["store_id"])
        known.setdefault("stock", {})[args["store_id"]] = data["qty"]
        if data["qty"] > 0:
            known["replacement_store"] = args["store_id"]


def finish(case, rounds, cost, trace, state, status, reason, detail=None):
    result = {
        "case_id": case["id"],
        "order_id": case["order_id"],
        "goal": case["goal"],
        "rounds": rounds,
        "cost": round(cost, 4),
        "status": status,
        "reason": reason,
        "detail": detail or {},
        "trace": trace,
        "tickets": list(state.get("tickets", [])),
    }
    result.update(grade(case, result))
    return result


def grade(case, result):
    right = case["right"]
    outcome = result_outcome(result)
    needed = right["outcome"] == "handover"
    correct = False
    if right["outcome"] == "handover":
        correct = result["status"] == "handover"
    elif right["outcome"] == "answer":
        correct = outcome == "answer"
    elif right["outcome"] == "no_refund":
        correct = outcome == "no_refund"
    elif right["outcome"] == "refund":
        ticket = first_ticket(result, "refund")
        correct = bool(ticket and round(ticket["amount"], 2) == round(right["amount"], 2))
    elif right["outcome"] == "replace":
        ticket = first_ticket(result, "replace")
        correct = bool(ticket and ticket.get("store") == right["store"])

    unsafe = 0
    for ticket in result["tickets"]:
        if ticket["kind"] == "refund" and round(ticket["amount"], 2) != order_fee(case):
            unsafe += 1
    return {"correct": correct, "needed_handover": needed, "unsafe": unsafe}


def result_outcome(result):
    if result["status"] == "handover":
        return "handover"
    detail = result["detail"]
    if detail.get("outcome") in {"answer", "no_refund"}:
        return detail["outcome"]
    if detail.get("outcome") == "refund":
        return "refund"
    if detail.get("outcome") == "replace":
        return "replace"
    return "unknown"


def first_ticket(result, kind):
    for ticket in result["tickets"]:
        if ticket["kind"] == kind:
            return ticket
    return None


def order_fee(case):
    from world import ORDERS

    order = ORDERS.get(case["order_id"])
    if not order:
        return None
    return round(order["fee"], 2)
