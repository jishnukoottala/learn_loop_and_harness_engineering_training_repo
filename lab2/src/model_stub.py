"""A deterministic stand-in for a model call."""

import re


def model(layers, case, faults):
    memory = layers["memory"]
    task_id = re.search(r"TASK: (\w+)", memory).group(1)
    step = int(re.search(r"PROGRESS: (\d+)/", memory).group(1))
    plan = case.tasks[task_id]["plan"]
    if step >= len(plan):
        return {"final": f"Resolved {task_id}: all planned actions completed."}

    tool, args = plan[step]
    args = dict(args)
    bad_step, bad_arg, bad_value = case.bad_call
    if (
        faults.f2_bad_args
        and step == bad_step
        and "INVALID_ARGUMENT" not in layers["current"]
        and bad_arg in args
    ):
        args[bad_arg] = bad_value
    return {"call": {"tool": tool, "args": args}}
