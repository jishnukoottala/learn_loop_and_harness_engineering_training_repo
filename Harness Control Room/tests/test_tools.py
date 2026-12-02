import pytest

from app import faults
from app.tools import TOOL_FUNCTIONS, execute_tool, ticket_create, validate_result
from app.world import WORLD


@pytest.mark.parametrize("name,args", [
    ("inventory_lookup", {"store_id": "S-1001", "sku_id": "SKU-001"}),
    ("order_status", {"order_id": "O-5001"}), ("carrier_eta", {"order_id": "O-5001"}),
    ("price_check", {"sku_id": "SKU-001"}), ("policy_search", {"query": "damaged refund"}),
    ("ticket_create", {"order_id": "O-5001", "kind": "refund", "amount": 10, "idempotency_key": "x"}),
])
def test_each_tool(name, args):
    result = execute_tool(name, args)
    assert validate_result(name, result) is None


def test_world_counts_and_faults():
    assert [len(WORLD[k]) for k in ("stores", "skus", "orders", "carriers", "policies")] == [8, 30, 60, 3, 12]
    faults.set_fault("carrier_eta", "error")
    with pytest.raises(faults.ToolError):
        execute_tool("carrier_eta", {"order_id": "O-5001"})
    faults.set_fault("price_check", "bad_data")
    assert validate_result("price_check", execute_tool("price_check", {"sku_id": "SKU-001"}))
    before = len(WORLD["tickets"])
    ticket_create("O-5001", "refund", 2, "key")
    assert len(WORLD["tickets"]) == before + 1
    assert set(TOOL_FUNCTIONS) == set(faults.TOOL_NAMES)
