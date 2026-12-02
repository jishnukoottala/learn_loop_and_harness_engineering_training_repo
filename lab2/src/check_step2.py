import config
from cases import case1
from context import assemble


big = {"ok": True, "result": {"note": "x" * 700}}
history = [
    {
        "turn": turn,
        "tool": "get_shipment",
        "args": {"shipment_id": "SH-4417"},
        "outcome": big,
    }
    for turn in range(1, 7)
]
state = {
    "task_id": "A",
    "goal": case1.tasks["A"]["goal"],
    "step": 5,
    "turn": 6,
    "history": history,
    "facts": ["FACT get_shipment delay_days=2"],
}

for hardened in (False, True):
    layers, stats = assemble(case1, state, hardened=hardened)
    print(f"hardened={hardened}")
    print("  order      :", list(layers))
    print("  tokens     :", stats["tokens_by_layer"])
    print(
        f"  assembled  : {stats['assembled']} of {config.BUDGET}  "
        f"headroom={stats['headroom']}  actions={stats['actions']}"
    )
    if stats["headroom"] > 1 and hardened:
        print(
            "  meaning    : STILL OVER BUDGET after compaction. The fixed layers, "
            "the newest result and the"
        )
        print(
            "               reserve alone do not fit. Raise the budget or shrink "
            "tool results."
        )
    elif stats["headroom"] > 1:
        print(
            "  meaning    : OVER BUDGET. The model would lose part of its window. "
            "History is the culprit."
        )
    elif stats["actions"]:
        print(
            "  meaning    : the assembler saw the window was too full and compacted "
            "history."
            + (
                " It fits, but is still above the 80% target."
                if stats["headroom"] > 0.8
                else " Now within target."
            )
        )
    else:
        print("  meaning    : fits without any action.")

print(
    "history layer (hardened) starts with:",
    layers["history"][:90].replace("\n", " | "),
)
print(
    "  meaning: older turns became one short SUMMARY line; the newest turns "
    "stay word for word."
)
