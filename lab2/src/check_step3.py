from cases import World, case1
from faults import Faults
from tools import dispatch, validate


def say(number, label, value, meaning):
    print(f"{number} {label:<16}: {value}")
    print(f"    meaning: {meaning}")


tool = case1.tool("find_alternate_sources")
say(
    1,
    "good call",
    validate(tool, {"sku": "SKU-88231", "qty": 40}),
    "empty list = no problems, the call may run.",
)
say(
    2,
    "wrong type",
    validate(tool, {"sku": "SKU-88231", "qty": "forty"}),
    "the model gets an exact reason it can fix.",
)
say(
    3,
    "missing arg",
    validate(tool, {"sku": "SKU-88231"}),
    "a required argument was left out.",
)
say(
    4,
    "unknown arg",
    validate(tool, {"sku": "S", "qty": 1, "colour": "red"}),
    "invented arguments are rejected, not ignored.",
)

world = World(Faults())
outcome, info = dispatch(tool, {"sku": "SKU-88231", "qty": "forty"}, world)
say(
    5,
    "dispatch bad",
    f"{outcome['error']['code']} | retryable = "
    f"{outcome['error']['retryable']} | uncaught = {info['uncaught']}",
    "the bad call came back as DATA. Nothing crashed and the loop can try again.",
)

world = World(Faults(f1_timeout=True))
outcome, info = dispatch(tool, {"sku": "SKU-88231", "qty": 40}, world)
say(
    6,
    "timeout",
    f"{outcome['error']['code']} | attempts = {info['attempts']}",
    "the service failed twice; the harness retried once, then reported it as data.",
)
outcome, info = dispatch(tool, {"sku": "SKU-88231", "qty": 40}, world)
say(
    7,
    "after recovery",
    f"{outcome['ok']} {outcome['result']}",
    "the next call works, and the result is trimmed to the fields a decision needs.",
)

transfer = case1.tool("create_transfer")
world = World(Faults(f4_dup=True))
args = {
    "from_store": "ST-2010",
    "to_store": "ST-1021",
    "sku": "SKU-88231",
    "qty": 40,
    "idempotency_key": "A-TR-0001",
}
outcome, info = dispatch(transfer, args, world)
say(
    8,
    "reply lost",
    f"{outcome['ok']} | attempts = {info['attempts']} | "
    f"ledger size = {len(world.ledger)}",
    "the write happened, the reply was lost, the retry reused the same key: ONE transfer.",
)

world = World(Faults(f4_dup=True))
outcome, info = dispatch(transfer, args, world, hardened=False)
say(
    9,
    "no key (naive)",
    f"{outcome['ok']} | attempts = {info['attempts']} | "
    f"ledger size = {len(world.ledger)}",
    "same fault, no key: the transfer ran TWICE (80 units moved instead of 40). This is the risk.",
)
