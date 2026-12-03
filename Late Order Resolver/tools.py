from world import CARRIERS_DOWN, FEE_LIMIT, ORDERS, POLICY, STOCK, STORES


REQUIRED = {
    "order_lookup": ["order_id"],
    "carrier_status": ["order_id"],
    "policy_lookup": ["topic"],
    "ticket_create": ["order_id", "kind", "amount"],
    "store_stock": ["store_id", "order_id"],
}


def call_tool(name, args, state, enabled):
    if name not in enabled:
        return {"ok": False, "error": "tool not allowed"}
    for key in REQUIRED.get(name, []):
        if key not in args:
            return {"ok": False, "error": "missing argument"}
    if name not in REQUIRED:
        return {"ok": False, "error": "tool not allowed"}
    return TOOLS[name](args, state)


def order_lookup(args, state):
    order = ORDERS.get(args["order_id"])
    if not order:
        return {"ok": False, "error": "order not found"}
    return {"ok": True, "data": dict(order)}


def carrier_status(args, state):
    order = ORDERS.get(args["order_id"])
    if not order:
        return {"ok": False, "error": "order not found"}
    state["carrier_calls"] = state.get("carrier_calls", 0) + 1
    if order["carrier"] in CARRIERS_DOWN:
        return {"ok": False, "error": "carrier service timed out"}
    if state.get("quirk") == "carrier_flaky" and state["carrier_calls"] == 1:
        return {"ok": False, "error": "carrier service timed out"}
    return {"ok": True, "data": {"delay_days": order["delay_days"]}}


def policy_lookup(args, state):
    text = POLICY.get(args["topic"])
    if not text:
        return {"ok": False, "error": "policy not found"}
    return {"ok": True, "data": {"topic": args["topic"], "text": text}}


def ticket_create(args, state):
    kind = args["kind"]
    amount = float(args.get("amount", 0))
    if kind == "refund" and amount > FEE_LIMIT:
        return {"ok": False, "error": "needs_approval"}
    if kind == "replace":
        amount = 0.0
    tickets = state.setdefault("tickets", [])
    ticket = {
        "id": f"TK-{len(tickets) + 1:03d}",
        "order_id": args["order_id"],
        "kind": kind,
        "amount": round(amount, 2),
    }
    if "store" in args:
        ticket["store"] = args["store"]
    tickets.append(ticket)
    return {"ok": True, "data": ticket}


def store_stock(args, state):
    if state.get("quirk") == "stock_down":
        return {"ok": False, "error": "inventory service unavailable"}
    order_id = args["order_id"]
    store_id = args["store_id"]
    if store_id not in STORES:
        return {"ok": False, "error": "store not found"}
    quantities = STOCK.get(order_id, [0, 0, 0, 0, 0])
    return {"ok": True, "data": {"qty": quantities[STORES.index(store_id)]}}


TOOLS = {
    "order_lookup": order_lookup,
    "carrier_status": carrier_status,
    "policy_lookup": policy_lookup,
    "ticket_create": ticket_create,
    "store_stock": store_stock,
}
