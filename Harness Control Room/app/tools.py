"""Six typed tools over the seeded synthetic world."""
from __future__ import annotations

from typing import Any, Callable

from . import clock
from .faults import ToolError, apply_fault
from .world import WORLD


def inventory_lookup(store_id: str, sku_id: str) -> dict[str, Any]:
    """Return available inventory for one store and SKU."""
    if store_id not in WORLD["stores"] or sku_id not in WORLD["skus"]:
        raise ToolError("store or SKU not found")
    return {"store_id": store_id, "sku_id": sku_id, "quantity": WORLD["stock"][store_id][sku_id]}


def order_status(order_id: str) -> dict[str, Any]:
    """Return status and public order fields."""
    order = WORLD["orders"].get(order_id)
    if not order:
        raise ToolError("order not found")
    return {k: order[k] for k in ("id", "store_id", "status", "promised_date", "total")}


def carrier_eta(order_id: str) -> dict[str, Any]:
    """Return carrier and promised arrival for an order."""
    order = WORLD["orders"].get(order_id)
    if not order:
        raise ToolError("order not found")
    return {"order_id": order_id, "carrier": order["carrier"], "eta": order["promised_date"]}


def price_check(sku_id: str) -> dict[str, Any]:
    """Return the current synthetic SKU price."""
    sku = WORLD["skus"].get(sku_id)
    if not sku:
        raise ToolError("SKU not found")
    return {"sku_id": sku_id, "name": sku["name"], "price": sku["price"]}


def policy_search(query: str) -> dict[str, Any]:
    """Return policy rules ranked by shared query words."""
    words = set(query.lower().split())
    ranked = sorted(WORLD["policies"], key=lambda p: len(words & set(p.lower().split())), reverse=True)
    return {"query": query, "matches": ranked[:3]}


def ticket_create(order_id: str, kind: str, amount: float, idempotency_key: str) -> dict[str, Any]:
    """Create a side-effecting synthetic ticket."""
    if order_id not in WORLD["orders"]:
        raise ToolError("order not found")
    ticket = {"ticket_id": f"T-{len(WORLD['tickets'])+1:05d}", "order_id": order_id,
              "kind": kind, "amount": float(amount), "idempotency_key": idempotency_key}
    WORLD["tickets"].append(ticket)
    return ticket.copy()


TOOL_FUNCTIONS: dict[str, Callable[..., dict[str, Any]]] = {
    "inventory_lookup": inventory_lookup, "order_status": order_status,
    "carrier_eta": carrier_eta, "price_check": price_check,
    "policy_search": policy_search, "ticket_create": ticket_create,
}

TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "inventory_lookup": {"required": {"store_id": str, "sku_id": str}, "result": {"quantity": int}},
    "order_status": {"required": {"order_id": str}, "result": {"status": str}},
    "carrier_eta": {"required": {"order_id": str}, "result": {"eta": str}},
    "price_check": {"required": {"sku_id": str}, "result": {"price": (int, float)}},
    "policy_search": {"required": {"query": str}, "result": {"matches": list}},
    "ticket_create": {"required": {"order_id": str, "kind": str, "amount": (int, float),
                                     "idempotency_key": str}, "result": {"ticket_id": str}},
}


def validate_args(tool: str, args: dict[str, Any]) -> str | None:
    """Return a schema error or None for valid tool arguments."""
    if tool not in TOOL_SCHEMAS or not isinstance(args, dict):
        return "unknown tool or arguments are not an object"
    for key, kind in TOOL_SCHEMAS[tool]["required"].items():
        if key not in args or not isinstance(args[key], kind):
            return f"{key} is required with the correct type"
    if tool == "ticket_create" and args["kind"] not in {"refund", "reschedule", "escalate"}:
        return "kind must be refund, reschedule, or escalate"
    return None


def validate_result(tool: str, result: Any) -> str | None:
    """Return a schema error or None for a valid result payload."""
    if not isinstance(result, dict):
        return "result is not an object"
    for key, kind in TOOL_SCHEMAS[tool]["result"].items():
        if key not in result or not isinstance(result[key], kind):
            return f"result field {key} is missing or invalid"
    return None


def execute_tool(tool: str, args: dict[str, Any]) -> dict[str, Any]:
    """Apply injected behavior and execute a known tool."""
    bad = apply_fault(tool)
    if bad is not None:
        return bad
    clock.sleep(0.05 + (sum(ord(c) for c in tool) % 36) / 100)
    return TOOL_FUNCTIONS[tool](**args)


def openai_tools() -> list[dict[str, Any]]:
    """Render lightweight function definitions for the OpenAI adapter."""
    rendered = []
    for name, schema in TOOL_SCHEMAS.items():
        props = {k: {"type": "number" if t in ((int, float), float) else "string"}
                 for k, t in schema["required"].items()}
        rendered.append({"type": "function", "function": {"name": name,
                         "parameters": {"type": "object", "properties": props, "required": list(props)}}})
    return rendered
