"""Two lab use cases expressed as tools, policies, and task plans."""

from collections import Counter
from dataclasses import dataclass

from tools import Tool, ToolTimeout


AS_OF = "2026-11-30T06:00Z"


class World:
    def __init__(self, faults):
        self.faults = faults
        self.calls = Counter()
        self.ledger = []
        self.idempotency = {}
        self.dup_fired = False


@dataclass
class Case:
    name: str
    system: str
    tools: list
    policies: list
    tasks: dict
    bad_call: tuple
    f1_tool: str
    f3_tool: str

    def tool(self, name):
        return next(tool for tool in self.tools if tool.name == name)


def _timeout_if_f1(world, name):
    world.calls[name] += 1
    if world.faults.f1_timeout and world.calls[name] <= 2:
        raise ToolTimeout()


def _write(world, args, label, payload):
    key = args.get("idempotency_key")
    if key and key in world.idempotency:
        return world.idempotency[key]

    world.ledger.append(label)
    result = {"status": "created", **payload}
    if key:
        world.idempotency[key] = result
    if world.faults.f4_dup and not world.dup_fired:
        world.dup_fired = True
        raise ToolTimeout()
    return result


def c1_inventory(args, world):
    return {
        "store_id": args["store_id"],
        "sku": args["sku"],
        "on_hand": 4,
        "as_of": AS_OF,
        "status": "LOW",
        "bins": [f"A{i}-{i * 3}" for i in range(1, 9)],
        "last_count_by": "cycle-count-bot",
        "shelf_tags": 12,
    }


def c1_shipment(args, world):
    event_count = 200 if world.faults.f3_oversize else 24
    events = [
        {
            "ts": f"2026-11-{(i % 28) + 1:02d}T0{i % 10}:00Z",
            "loc": f"DC-{i % 5}",
            "note": "scan in transit checkpoint",
        }
        for i in range(event_count)
    ]
    return {
        "shipment_id": args["shipment_id"],
        "carrier": "FleetCo-12",
        "eta": "2026-12-02",
        "delay_days": 2,
        "events": events,
    }


def c1_alt(args, world):
    _timeout_if_f1(world, "find_alternate_sources")
    candidates = [
        {
            "store_id": f"ST-{2000 + 10 * i}",
            "on_hand": 12 + 9 * i,
            "distance_km": 8 + 6 * i,
            "dc_zone": "Z1",
        }
        for i in range(6)
    ]
    return {"sku": args["sku"], "qty_needed": args["qty"], "candidates": candidates}


def c1_transfer(args, world):
    return _write(
        world,
        args,
        f"{args['from_store']}->{args['to_store']}:{args['sku']}:{args['qty']}",
        {
            "transfer_id": "TR-" + args.get("idempotency_key", "x")[-4:],
            "qty": args["qty"],
        },
    )


def _required_string():
    return {"type": "str", "required": True}


case1 = Case(
    name="Case 1: Inventory and Fulfillment Exception Agent",
    system=(
        "You resolve Walmart fulfillment exceptions. Use tools, never "
        "guess stock. Follow policy. Finish with one decision."
    ),
    tools=[
        Tool(
            "get_inventory",
            "Current on-hand for one store and SKU.",
            {"store_id": _required_string(), "sku": _required_string()},
            c1_inventory,
            lambda result: {
                key: result[key]
                for key in ("store_id", "sku", "on_hand", "as_of", "status")
            },
        ),
        Tool(
            "get_shipment",
            "Shipment status and ETA.",
            {"shipment_id": _required_string()},
            c1_shipment,
            lambda result: {
                "shipment_id": result["shipment_id"],
                "eta": result["eta"],
                "delay_days": result["delay_days"],
                "last_events": result["events"][-2:],
            },
        ),
        Tool(
            "find_alternate_sources",
            "Stores that can cover a shortfall.",
            {
                "sku": _required_string(),
                "qty": {"type": "int", "required": True, "min": 1},
            },
            c1_alt,
            lambda result: {
                "sku": result["sku"],
                "candidates": [
                    {"store_id": candidate["store_id"], "on_hand": candidate["on_hand"]}
                    for candidate in result["candidates"]
                    if candidate["on_hand"] >= result["qty_needed"]
                ][:2],
            },
        ),
        Tool(
            "create_transfer",
            "Create a store-to-store transfer.",
            {
                "from_store": _required_string(),
                "to_store": _required_string(),
                "sku": _required_string(),
                "qty": {"type": "int", "required": True, "min": 1},
                "idempotency_key": _required_string(),
            },
            c1_transfer,
            lambda result: result,
            side_effect=True,
        ),
    ],
    policies=[
        {
            "keywords": "late truck shipment delay eta",
            "text": "POLICY late-truck: if delay is 2 days or more and on-hand is low, source from an alternate store.",
        },
        {
            "keywords": "stock out low on_hand inventory",
            "text": "POLICY low-stock: treat on_hand under 10 as low; protect the 2-day demand.",
        },
        {
            "keywords": "transfer create store quantity",
            "text": "POLICY transfer: transfers over 100 units need approval; under 100 may auto-create with an idempotency key.",
        },
        {
            "keywords": "alternate source store distance",
            "text": "POLICY sourcing: prefer the nearest store that keeps its own on-hand above 10.",
        },
        {
            "keywords": "short ship carrier claim",
            "text": "POLICY short-ship: record the carrier claim and request a replacement shipment.",
        },
        {
            "keywords": "holiday hours staffing",
            "text": "POLICY staffing: holiday staffing rules apply to store labour, not to inventory moves.",
        },
    ],
    tasks={
        "A": {
            "goal": "Late truck SH-4417 for SKU-88231 at ST-1021: restore 40 units.",
            "plan": [
                ("get_shipment", {"shipment_id": "SH-4417"}),
                ("get_inventory", {"store_id": "ST-1021", "sku": "SKU-88231"}),
                ("find_alternate_sources", {"sku": "SKU-88231", "qty": 40}),
                (
                    "create_transfer",
                    {
                        "from_store": "ST-2010",
                        "to_store": "ST-1021",
                        "sku": "SKU-88231",
                        "qty": 40,
                        "idempotency_key": "A-TR-0001",
                    },
                ),
            ],
        },
        "B": {
            "goal": "Stock-out risk for SKU-55102 at ST-1088: restore 30 units.",
            "plan": [
                ("get_inventory", {"store_id": "ST-1088", "sku": "SKU-55102"}),
                ("get_shipment", {"shipment_id": "SH-5120"}),
                ("find_alternate_sources", {"sku": "SKU-55102", "qty": 30}),
                (
                    "create_transfer",
                    {
                        "from_store": "ST-2010",
                        "to_store": "ST-1088",
                        "sku": "SKU-55102",
                        "qty": 30,
                        "idempotency_key": "B-TR-0002",
                    },
                ),
            ],
        },
        "C": {
            "goal": "Short ship on SH-6010 for SKU-77410 at ST-1130: restore 20 units.",
            "plan": [
                ("get_shipment", {"shipment_id": "SH-6010"}),
                ("get_inventory", {"store_id": "ST-1130", "sku": "SKU-77410"}),
                ("find_alternate_sources", {"sku": "SKU-77410", "qty": 20}),
                (
                    "create_transfer",
                    {
                        "from_store": "ST-2020",
                        "to_store": "ST-1130",
                        "sku": "SKU-77410",
                        "qty": 20,
                        "idempotency_key": "C-TR-0003",
                    },
                ),
            ],
        },
    },
    bad_call=(2, "qty", "forty"),
    f1_tool="find_alternate_sources",
    f3_tool="get_shipment",
)


def c2_log(args, world):
    line_count = 160 if world.faults.f3_oversize else 36
    lines = [f"[{i:03d}] step compile module orders-svc ok" for i in range(line_count - 3)]
    lines += [
        "[ERR] OrdersServiceTest.testTotals expected 41.50 but was 41.499999",
        "[ERR] build step failed: unit-tests",
        "[END] exit code 1",
    ]
    return {"pipeline_id": args["pipeline_id"], "log": lines}


def c2_tests(args, world):
    _timeout_if_f1(world, "get_failing_tests")
    failing = [
        {
            "test": "OrdersServiceTest.testTotals",
            "error": "AssertionError rounding",
            "file": "OrderTotals.java",
            "line": 88,
        },
        {
            "test": "OrdersServiceTest.testTax",
            "error": "AssertionError rounding",
            "file": "OrderTotals.java",
            "line": 120,
        },
    ]
    return {
        "pipeline_id": args["pipeline_id"],
        "failing": failing,
        "passed": 412,
        "owner_team": "orders",
        "flaky_history": [0, 0, 1, 0],
    }


def c2_patch(args, world):
    return _write(
        world,
        args,
        f"patch:{args['file']}",
        {
            "branch": "heal/" + args.get("idempotency_key", "none"),
            "file": args["file"],
        },
    )


def c2_rerun(args, world):
    return _write(
        world,
        args,
        f"rerun:{args['pipeline_id']}",
        {"run_id": "RN-" + args.get("idempotency_key", "none")[-4:]},
    )


case2 = Case(
    name="Case 2: Legacy Migration and CI Self-Healing Agent",
    system=(
        "You repair failing Walmart CI pipelines for migrated services. Read "
        "logs, propose the smallest patch, rerun once. Finish with one decision."
    ),
    tools=[
        Tool(
            "get_build_log",
            "Build log for a pipeline.",
            {"pipeline_id": _required_string()},
            c2_log,
            lambda result: {
                "pipeline_id": result["pipeline_id"],
                "errors": [line for line in result["log"] if line.startswith("[ERR]")][:3],
                "lines": len(result["log"]),
            },
        ),
        Tool(
            "get_failing_tests",
            "Failing tests for a pipeline.",
            {
                "pipeline_id": _required_string(),
                "max_items": {"type": "int", "required": False, "min": 1},
            },
            c2_tests,
            lambda result: {
                "pipeline_id": result["pipeline_id"],
                "failing": [
                    {"test": test["test"], "file": test["file"], "line": test["line"]}
                    for test in result["failing"]
                ],
                "passed": result["passed"],
            },
        ),
        Tool(
            "propose_patch",
            "Create a patch branch with a one-line summary.",
            {
                "file": _required_string(),
                "summary": _required_string(),
                "idempotency_key": _required_string(),
            },
            c2_patch,
            lambda result: result,
            side_effect=True,
        ),
        Tool(
            "rerun_pipeline",
            "Re-run a pipeline.",
            {"pipeline_id": _required_string(), "idempotency_key": _required_string()},
            c2_rerun,
            lambda result: result,
            side_effect=True,
        ),
    ],
    policies=[
        {
            "keywords": "build log error failed pipeline",
            "text": "POLICY triage: read the first error, not the last; fix one cause at a time.",
        },
        {
            "keywords": "failing tests flaky rerun",
            "text": "POLICY flaky: a test that failed once in four runs is flaky; do not patch code for it.",
        },
        {
            "keywords": "patch file change branch",
            "text": "POLICY patch: patch only the failing file; no schema or dependency changes.",
        },
        {
            "keywords": "rerun pipeline attempts",
            "text": "POLICY rerun: at most one rerun per patch; escalate if it fails again.",
        },
        {
            "keywords": "rounding decimal totals money",
            "text": "POLICY money: use decimal arithmetic for currency; never floating point.",
        },
        {
            "keywords": "migration legacy parity service",
            "text": "POLICY parity: migrated output must match legacy output to the cent.",
        },
    ],
    tasks={
        "A": {
            "goal": "Pipeline PL-7731 for orders-svc fails in unit tests. Heal it.",
            "plan": [
                ("get_build_log", {"pipeline_id": "PL-7731"}),
                ("get_failing_tests", {"pipeline_id": "PL-7731", "max_items": 5}),
                (
                    "propose_patch",
                    {
                        "file": "OrderTotals.java",
                        "summary": "use BigDecimal for totals",
                        "idempotency_key": "A-PT-0001",
                    },
                ),
                (
                    "rerun_pipeline",
                    {"pipeline_id": "PL-7731", "idempotency_key": "A-RR-0001"},
                ),
            ],
        },
        "B": {
            "goal": "Pipeline PL-7802 for pricing-svc fails in unit tests. Heal it.",
            "plan": [
                ("get_build_log", {"pipeline_id": "PL-7802"}),
                ("get_failing_tests", {"pipeline_id": "PL-7802", "max_items": 5}),
                (
                    "propose_patch",
                    {
                        "file": "OrderTotals.java",
                        "summary": "use BigDecimal for tax",
                        "idempotency_key": "B-PT-0002",
                    },
                ),
                (
                    "rerun_pipeline",
                    {"pipeline_id": "PL-7802", "idempotency_key": "B-RR-0002"},
                ),
            ],
        },
        "C": {
            "goal": "Pipeline PL-7915 for cart-svc fails in unit tests. Heal it.",
            "plan": [
                ("get_build_log", {"pipeline_id": "PL-7915"}),
                ("get_failing_tests", {"pipeline_id": "PL-7915", "max_items": 5}),
                (
                    "propose_patch",
                    {
                        "file": "OrderTotals.java",
                        "summary": "round half up at line 88",
                        "idempotency_key": "C-PT-0003",
                    },
                ),
                (
                    "rerun_pipeline",
                    {"pipeline_id": "PL-7915", "idempotency_key": "C-RR-0003"},
                ),
            ],
        },
    },
    bad_call=(1, "max_items", "all"),
    f1_tool="get_failing_tests",
    f3_tool="get_build_log",
)


CASES = {"1": case1, "2": case2}
