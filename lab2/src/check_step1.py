import config
from cases import CASES
from tokens import count
from tools import render_schemas


print(
    "budget",
    config.BUDGET,
    "| reserve",
    config.OUTPUT_RESERVE,
    "| soft limit",
    int(config.SOFT_LIMIT * config.BUDGET),
)
print(
    f"  meaning: each turn may use {config.BUDGET} tokens; "
    f"{config.OUTPUT_RESERVE} are kept for the answer; we compact above "
    f"{int(config.SOFT_LIMIT * config.BUDGET)} ({config.SOFT_LIMIT:.0%})."
)
for case in CASES.values():
    print(case.name)
    print("  tools :", [tool.name for tool in case.tools])
    print("  tasks :", list(case.tasks))
    print("  tool-schema tokens:", count(render_schemas(case.tools)))
print(
    "  meaning: the tool-schema tokens are a fixed cost paid on EVERY turn. "
    "More tools = bigger fixed cost."
)
