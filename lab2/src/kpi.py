import config


def compute(log, replay_pair, done, tasks, ledger_n, expected_effects):
    turns = [record for record in log if "assembled" in record]
    calls = [record for record in log if record.get("tool")]
    handled_errors = sum(
        1
        for record in calls
        if record.get("error_code") and not record.get("uncaught")
    )
    uncaught_errors = sum(1 for record in calls if record.get("uncaught"))
    tokens = sum(
        sum(record["tokens_by_layer"].values()) + record["tokens_out"]
        for record in turns
    )
    identical, total = replay_pair
    return {
        "K1 peak headroom %": round(
            100 * max(record["headroom"] for record in turns), 1
        ),
        "K2 first-try valid %": round(
            100
            * sum(1 for record in calls if record.get("valid") is True)
            / max(1, len(calls)),
            1,
        ),
        "K3 errors handled %": (
            round(
                100 * handled_errors / (handled_errors + uncaught_errors),
                1,
            )
            if handled_errors + uncaught_errors
            else 100.0
        ),
        "K3 uncaught": uncaught_errors,
        "K4 replay fidelity %": round(100 * identical / max(1, total), 1),
        "K5 tokens per task": round(tokens / done) if done else None,
        "K5 cost per task $": (
            round(tokens / done * config.PRICE_PER_MTOK / 1e6, 5)
            if done
            else None
        ),
        "tasks done": f"{done}/{tasks}",
        "side effects (expected)": f"{ledger_n} ({expected_effects})",
    }


def verdicts(report, expected_effects, stops):
    output = []

    k1 = report["K1 peak headroom %"]
    if k1 <= 80:
        output.append(
            (
                "GREEN",
                "K1 headroom",
                f"{k1}% of the budget at the busiest turn. The window fits with room to spare.",
            )
        )
    elif k1 <= 100:
        output.append(
            (
                "AMBER",
                "K1 headroom",
                f"{k1}% at the busiest turn. Nearly full: shrink tool results or compact history.",
            )
        )
    else:
        output.append(
            (
                "RED",
                "K1 headroom",
                f"{k1}% means OVER budget. The model would lose part of its window.",
            )
        )

    k2 = report["K2 first-try valid %"]
    status = "GREEN" if k2 >= 95 else ("AMBER" if k2 >= 80 else "RED")
    message = (
        "Almost every call was valid on the first try."
        if k2 >= 95
        else f"{round(100 - k2)}% of calls were malformed. Tighten argument types, enums and tool descriptions."
    )
    output.append((status, "K2 valid calls", f"{k2}% valid first time. {message}"))

    uncaught = report["K3 uncaught"]
    if uncaught:
        output.append(
            (
                "RED",
                "K3 errors",
                f"{uncaught} uncaught crash(es). A tool error killed the run. Return errors as data instead.",
            )
        )
    else:
        output.append(
            (
                "GREEN",
                "K3 errors",
                "No crashes. Every error came back as data the loop can act on.",
            )
        )

    k4 = report["K4 replay fidelity %"]
    if k4 >= 100:
        output.append(
            (
                "GREEN",
                "K4 replay",
                "Every turn can be rebuilt exactly, so any failure can be debugged by replay.",
            )
        )
    else:
        output.append(
            (
                "RED",
                "K4 replay",
                f"Only {k4}% of turns replay identically. "
                "Hidden state (clock, random, a global) is leaking into the context.",
            )
        )

    k5 = report["K5 tokens per task"]
    if k5 is None:
        output.append(
            (
                "RED",
                "K5 cost",
                "No task finished, so cost per task is not meaningful.",
            )
        )
    else:
        output.append(
            (
                "INFO",
                "K5 cost",
                f"{k5} tokens per finished task (about ${report['K5 cost per task $']}). "
                "Lower is better: compare before and after each change.",
            )
        )

    actual_effects = int(report["side effects (expected)"].split()[0])
    if actual_effects == expected_effects:
        output.append(
            (
                "GREEN",
                "Side effects",
                f"{actual_effects} real-world actions, exactly as expected. Nothing duplicated.",
            )
        )
    elif actual_effects > expected_effects:
        output.append(
            (
                "RED",
                "Side effects",
                f"{actual_effects} actions but only {expected_effects} expected: "
                "a retry repeated a write. Use idempotency keys.",
            )
        )
    else:
        output.append(
            (
                "AMBER",
                "Side effects",
                f"{actual_effects} of {expected_effects} expected actions happened (tasks stopped early).",
            )
        )

    for task_id, stop_reason in stops.items():
        if stop_reason == "crash":
            output.append(
                (
                    "RED",
                    f"Task {task_id}",
                    "Stopped by a crash: an unhandled tool failure.",
                )
            )
        elif stop_reason == "context_overflow":
            output.append(
                (
                    "RED",
                    f"Task {task_id}",
                    "Stopped: the context grew past the budget (a result was too large).",
                )
            )
    return output
