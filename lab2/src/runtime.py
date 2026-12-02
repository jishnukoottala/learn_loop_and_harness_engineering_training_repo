import copy
import json
import os
import time

import config
from context import assemble, context_hash
from model_stub import model
from tokens import count
from tools import dispatch, validate


def new_state(case, task_id):
    return {
        "task_id": task_id,
        "goal": case.tasks[task_id]["goal"],
        "step": 0,
        "turn": 0,
        "history": [],
        "facts": [],
    }


def run_task(case, task_id, world, run_dir, hardened, faults, log):
    """Run stateless turns by loading and saving state on every pass."""
    os.makedirs(run_dir, exist_ok=True)
    state_path = os.path.join(run_dir, f"state_{task_id}.json")
    with open(state_path, "w", encoding="utf-8") as state_file:
        json.dump(new_state(case, task_id), state_file)

    stop = "max_turns"
    for _ in range(config.MAX_TURNS):
        with open(state_path, encoding="utf-8") as state_file:
            state = json.load(state_file)
        state_before = copy.deepcopy(state)
        turn = state["turn"] + 1
        layers, stats = assemble(case, state, hardened, faults.leak_clock)
        record = {
            "task": task_id,
            "turn": turn,
            "hardened": hardened,
            "state_before": state_before,
            "context_hash": context_hash(layers),
            "tokens_by_layer": stats["tokens_by_layer"],
            "assembled": stats["assembled"],
            "headroom": stats["headroom"],
            "actions": stats["actions"],
            "tool": None,
            "args": None,
            "valid": None,
            "attempts": 0,
            "outcome_ok": None,
            "error_code": None,
            "uncaught": False,
            "tokens_out": 0,
            "latency_ms": 0,
            "stop_reason": None,
        }

        if stats["assembled"] > config.BUDGET:
            stop = "context_overflow"
            record["stop_reason"] = stop
            log.append(record)
            break

        started = time.perf_counter()
        model_out = model(layers, case, faults)
        record["model_out"] = model_out
        record["tokens_out"] = count(json.dumps(model_out))
        if "final" in model_out:
            stop = "done"
            record["stop_reason"] = stop
            log.append(record)
            break

        call = model_out["call"]
        tool = case.tool(call["tool"])
        record["tool"] = call["tool"]
        record["args"] = call["args"]
        try:
            outcome, info = dispatch(tool, call["args"], world, hardened)
        except Exception as exception:
            record.update(
                uncaught=True,
                valid=not validate(tool, call["args"]),
                error_code=type(exception).__name__,
                stop_reason="crash",
            )
            log.append(record)
            stop = "crash"
            break

        record.update(
            valid=info["valid"],
            attempts=info["attempts"],
            outcome_ok=outcome["ok"],
            error_code=None if outcome["ok"] else outcome["error"]["code"],
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        state["history"].append(
            {
                "turn": turn,
                "tool": call["tool"],
                "args": call["args"],
                "outcome": outcome,
            }
        )
        state["turn"] = turn
        if outcome["ok"]:
            state["step"] += 1
            state["facts"].append(
                f"FACT {call['tool']} " + json.dumps(outcome["result"])[:60]
            )

        with open(state_path, "w", encoding="utf-8") as state_file:
            json.dump(state, state_file)
        log.append(record)
    else:
        log.append(
            {
                "task": task_id,
                "turn": config.MAX_TURNS + 1,
                "stop_reason": "max_turns",
                "tool": None,
            }
        )
    return stop


def replay(case, log, faults):
    """Rebuild logged turns and compare their context and model output."""
    identical = 0
    total = 0
    for record in log:
        if "state_before" not in record or "model_out" not in record:
            continue
        layers, _ = assemble(
            case,
            copy.deepcopy(record["state_before"]),
            record["hardened"],
            faults.leak_clock,
        )
        total += 1
        identical += int(
            context_hash(layers) == record["context_hash"]
            and model(layers, case, faults) == record["model_out"]
        )
    return identical, total
