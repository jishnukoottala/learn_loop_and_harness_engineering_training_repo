from app import clock, faults
from app.config import load_config
from app.gateway import Gateway
from app.tracer import Tracer
from app.world import WORLD


def make_gateway(**changes):
    cfg = load_config(); cfg.update(changes)
    return Gateway(cfg, Tracer())


def test_blocks_schema_approval_and_bad_result():
    gateway = make_gateway()
    assert gateway.call("unknown", {}, "x")["status"] == "blocked"
    assert gateway.call("order_status", {}, "x")["status"] == "blocked"
    assert gateway.call("ticket_create", {"order_id": "O-5001", "kind": "refund", "amount": 250,
                                          "idempotency_key": "a"}, "x")["status"] == "needs_approval"
    faults.set_fault("price_check", "bad_data")
    assert gateway.call("price_check", {"sku_id": "SKU-001"}, "x")["status"] == "error"


def test_idempotency_and_duplicate_effect():
    args = {"order_id": "O-5001", "kind": "refund", "amount": 40, "idempotency_key": "same"}
    gateway = make_gateway()
    gateway.call("ticket_create", args, "a"); gateway.call("ticket_create", args, "b")
    assert len(WORLD["tickets"]) == 1
    gateway = make_gateway(idempotency_enabled=False)
    gateway.call("ticket_create", args, "c"); gateway.call("ticket_create", args, "d")
    assert len(WORLD["tickets"]) == 3


def test_retry_and_circuit_recovery():
    attempts = {"n": 0}
    gateway = make_gateway(tool_retries=1, circuit_fail_threshold=2, circuit_cooldown_s=1)
    original = gateway.executor
    def flaky(tool, args):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise faults.ToolError("once")
        return original(tool, args)
    gateway.executor = flaky
    assert gateway.call("order_status", {"order_id": "O-5001"}, "r")["status"] == "ok"
    gateway.cfg["tool_retries"] = 0
    faults.set_fault("carrier_eta", "error")
    for _ in range(2): gateway.call("carrier_eta", {"order_id": "O-5001"}, "r")
    assert gateway.circuits["carrier_eta"]["state"] == "open"
    clock.sleep(1.1); faults.clear_faults()
    assert gateway.call("carrier_eta", {"order_id": "O-5001"}, "r")["status"] == "ok"
    assert gateway.circuits["carrier_eta"]["state"] == "closed"
