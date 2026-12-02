import hashlib
import json
import time

import config
from tokens import count
from tools import render_schemas


LAYER_ORDER = ["system", "tools", "retrieved", "memory", "history", "current"]


def _score(policy_keywords, query):
    query_words = set(query.lower().split())
    keywords = set(policy_keywords.lower().split())
    return len(query_words & keywords) / max(1, len(keywords))


def retrieve(case, state, k):
    query = state["goal"] + " " + " ".join(
        entry["tool"] for entry in state["history"][-1:]
    )
    ranked = sorted(
        ((_score(policy["keywords"], query), policy) for policy in case.policies),
        key=lambda item: -item[0],
    )
    return [
        policy["text"]
        for score, policy in ranked
        if score >= config.RELEVANCE_FLOOR
    ][:k]


def render_turn(history_entry):
    return (
        f"T{history_entry['turn']} CALL {history_entry['tool']} "
        f"{json.dumps(history_entry['args'])} -> "
        f"{json.dumps(history_entry['outcome'])}"
    )


def summarize_turn(history_entry):
    outcome = history_entry["outcome"]
    status = "ok" if outcome.get("ok") else "error " + outcome["error"]["code"]
    return f"T{history_entry['turn']} {history_entry['tool']} {status}"


def assemble(case, state, hardened=True, leak_clock=False):
    """Build and measure a context window without modifying state."""
    actions = []
    retrieval_count = config.RETRIEVE_TOP_K
    history_entries = state["history"]
    prior_entries = history_entries[:-1]
    last_entry = history_entries[-1] if history_entries else None

    def build(k, compact):
        system = case.system + (
            f" [clock {time.time_ns()}]" if leak_clock else ""
        )
        facts = "\n".join(state["facts"])
        memory = (
            f"TASK: {state['task_id']}\n"
            f"GOAL: {state['goal']}\n"
            f"PROGRESS: {state['step']}/"
            f"{len(case.tasks[state['task_id']]['plan'])}\n"
            f"{facts}"
        )

        if compact and len(prior_entries) > config.KEEP_LAST_TURNS:
            older = prior_entries[:-config.KEEP_LAST_TURNS]
            newer = prior_entries[-config.KEEP_LAST_TURNS:]
            history = "SUMMARY: " + "; ".join(
                summarize_turn(entry) for entry in older
            )
            history += "\n" + "\n".join(render_turn(entry) for entry in newer)
        else:
            history = "\n".join(render_turn(entry) for entry in prior_entries)

        current = "NEW INPUT: " + (
            json.dumps(last_entry["outcome"]) if last_entry else "begin task"
        )
        return {
            "system": system,
            "tools": render_schemas(case.tools),
            "retrieved": "\n".join(retrieve(case, state, k)),
            "memory": memory,
            "history": history,
            "current": current,
        }

    def total_tokens(layers):
        return sum(count(value) for value in layers.values()) + config.OUTPUT_RESERVE

    layers = build(retrieval_count, False)
    if hardened and total_tokens(layers) > config.SOFT_LIMIT * config.BUDGET:
        layers = build(retrieval_count, True)
        actions.append("compact_history")

    if (
        hardened
        and total_tokens(layers) > config.SOFT_LIMIT * config.BUDGET
        and retrieval_count > 1
    ):
        layers = build(1, True)
        actions.append("trim_retrieval")

    total = total_tokens(layers)
    stats = {
        "tokens_by_layer": {name: count(layers[name]) for name in LAYER_ORDER},
        "assembled": total,
        "actions": actions,
        "headroom": round(total / config.BUDGET, 3),
    }
    return layers, stats


def context_hash(layers):
    serialized = json.dumps(layers, sort_keys=True).encode()
    return hashlib.sha256(serialized).hexdigest()[:12]
