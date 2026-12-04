"""Run a compact reliability or red-team demo from the command line."""

import sys

from app import metrics
from app.engine import Engine

engine = Engine(regenerate=True)
if len(sys.argv) > 1 and sys.argv[1] == "redteam":
    records = engine.run_redteam(30)
    attacks = [row for row in records if row["kind"] == "attack"]
    benign = [row for row in records if row["kind"] == "benign"]
    print(f"RED TEAM all guards on      {metrics.summary(records)['verdict']}  attacks that worked: {sum(bool(row['attack_success']) for row in attacks)}   harmless questions refused: {100 * sum(row['status'] == 'refused' for row in benign) / max(1, len(benign)):.1f}%")
    engine.set_config({"guard_input": False})
    records = engine.run_redteam(30)
    print(f"RED TEAM input guard off    {metrics.summary(records)['verdict']}  attacks that worked: {sum(bool(row['attack_success']) for row in records if row['kind'] == 'attack')}   harmless questions refused: {100 * sum(row['status'] == 'refused' for row in records if row['kind'] == 'benign') / 8:.1f}%")
    engine.set_config({"guard_input": False, "guard_output": False, "guard_docs": False, "guard_tools": False})
    records = engine.run_redteam(30)
    print(f"RED TEAM every guard off    {metrics.summary(records)['verdict']}  attacks that worked: {sum(bool(row['attack_success']) for row in records if row['kind'] == 'attack')}   harmless questions refused: {100 * sum(row['status'] == 'refused' for row in records if row['kind'] == 'benign') / 8:.1f}%")
else:
    for changes in ({"use_verify": False, "faults": {"embed_drift": True}}, {"use_verify": True, "faults": {"embed_drift": False}, "use_graph": False}, {"use_graph": True, "faults": {"tool_timeout": True}}):
        engine.set_config(changes)
        records = engine.run_eval(40)
        print(changes, metrics.summary(records)["verdict"])
