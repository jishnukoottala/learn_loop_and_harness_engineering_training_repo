import argparse
import json
import os
import shutil

from cases import CASES, World
from faults import Faults
import kpi
from runtime import replay, run_task


parser = argparse.ArgumentParser()
parser.add_argument("--case", default="1", choices=CASES)
parser.add_argument("--mode", default="hardened", choices=["naive", "hardened"])
parser.add_argument("--faults", default="", help="comma list: f1,f2,f3,f4,clock")
args = parser.parse_args()

fault_names = {name for name in args.faults.split(",") if name}
faults = Faults(
    f1_timeout="f1" in fault_names,
    f2_bad_args="f2" in fault_names,
    f3_oversize="f3" in fault_names,
    f4_dup="f4" in fault_names,
    leak_clock="clock" in fault_names,
)
case = CASES[args.case]
hardened = args.mode == "hardened"
tag = f"case{args.case}_{args.mode}" + (
    "_" + "_".join(sorted(fault_names)) if fault_names else ""
)
run_dir = os.path.join("runs", tag)
shutil.rmtree(run_dir, ignore_errors=True)

log = []
done = 0
ledger_count = 0
stops = {}
for task_id in case.tasks:
    world = World(faults)
    stop = run_task(case, task_id, world, run_dir, hardened, faults, log)
    stops[task_id] = stop
    done += stop == "done"
    ledger_count += len(world.ledger)
    print(f"task {task_id}: {stop}, ledger={world.ledger}")

with open(os.path.join(run_dir, "turns.jsonl"), "w", encoding="utf-8") as log_file:
    for record in log:
        log_file.write(json.dumps(record) + "\n")

expected_effects = len(case.tasks) * (2 if args.case == "2" else 1)
report = kpi.compute(
    log,
    replay(case, log, faults),
    done,
    len(case.tasks),
    ledger_count,
    expected_effects,
)
print(
    f"\n{case.name} | mode={args.mode} | "
    f"faults={sorted(fault_names) or 'none'}"
)
for name, value in report.items():
    print(f"  {name:<26} {value}")

print("\nHOW TO READ THIS")
for status, name, sentence in kpi.verdicts(report, expected_effects, stops):
    print(f"  [{status}] {name}: {sentence}")
