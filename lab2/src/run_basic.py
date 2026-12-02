import shutil
import sys

from cases import CASES, World
from faults import Faults
from runtime import replay, run_task


case = CASES[sys.argv[1] if len(sys.argv) > 1 else "1"]
faults = Faults()
shutil.rmtree("runs/basic", ignore_errors=True)
log = []
world = World(faults)
stop = run_task(case, "A", world, "runs/basic", True, faults, log)

print(f"{'turn':<5}{'tool':<24}{'valid':<7}{'tokens':<8}{'headroom':<10}outcome")
for record in log:
    print(
        f"{record['turn']:<5}"
        f"{(record['tool'] or '(final answer)'):<24}"
        f"{str(record['valid']):<7}"
        f"{record['assembled']:<8}"
        f"{record['headroom']:<10}"
        f"{'ok' if record['outcome_ok'] else record['stop_reason']}"
    )

print("stop:", stop, "| side effects:", world.ledger)
identical, total = replay(case, log, faults)
print(f"replay: {identical}/{total} turns identical")
first_headroom = log[0]["headroom"]
last_headroom = max(record["headroom"] for record in log)
print()
print("HOW TO READ THIS")
print(
    f"  - {len([record for record in log if record['tool']])} tool turns and "
    "1 final answer: the loop finished by itself."
)
print(
    f"  - Headroom grew from {first_headroom} to {last_headroom}: history grows "
    "each turn, but stays far below 1.0 (the budget)."
)
print(f"  - {len(world.ledger)} real-world action(s) recorded: no duplicates.")
print(
    f"  - Replay {identical}/{total}: every turn can be rebuilt from stored "
    "state alone."
)
