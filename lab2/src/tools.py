import json
from dataclasses import dataclass
from typing import Callable

import config
from tokens import count


class ToolTimeout(Exception):
    pass


@dataclass
class Tool:
    name: str
    description: str
    params: dict
    fn: Callable
    shape: Callable
    side_effect: bool = False


def render_schemas(tools):
    lines = []
    for tool in tools:
        params = ", ".join(
            f"{name}:{spec['type']}" + ("*" if spec.get("required") else "")
            for name, spec in tool.params.items()
        )
        kind = "WRITE" if tool.side_effect else "READ"
        lines.append(f"- {tool.name}({params}) [{kind}] {tool.description}")
    return "\n".join(lines)


def validate(tool, args):
    """Return argument problems; an empty list means the call is valid."""
    problems = []
    for name in args:
        if name not in tool.params:
            problems.append(f"unknown argument '{name}'")

    for name, spec in tool.params.items():
        if name not in args:
            if spec.get("required"):
                problems.append(f"missing required argument '{name}'")
            continue

        value = args[name]
        if spec["type"] == "int" and (
            not isinstance(value, int) or isinstance(value, bool)
        ):
            problems.append(
                f"'{name}' must be an integer, got {type(value).__name__} {value!r}"
            )
        elif spec["type"] == "str" and not isinstance(value, str):
            problems.append(
                f"'{name}' must be a string, got {type(value).__name__} {value!r}"
            )
        elif "enum" in spec and value not in spec["enum"]:
            problems.append(f"'{name}' must be one of {spec['enum']}")
        elif "min" in spec and isinstance(value, int) and value < spec["min"]:
            problems.append(f"'{name}' must be at least {spec['min']}")
    return problems


def error(code, retryable, msg, suggestion, attempt=1):
    return {
        "ok": False,
        "error": {
            "code": code,
            "retryable": retryable,
            "message_for_model": msg,
            "suggestion": suggestion,
            "attempt": attempt,
        },
    }


def clip(obj, limit=config.MAX_RESULT_TOKENS):
    """Shrink lists and then truncate JSON text until the result fits."""
    text = json.dumps(obj)
    while count(text) > limit and isinstance(obj, dict):
        lists = [
            name
            for name, value in obj.items()
            if isinstance(value, list) and len(value) > 1
        ]
        if not lists:
            break
        name = lists[0]
        obj[name] = obj[name][: max(1, len(obj[name]) // 2)]
        text = json.dumps(obj)
    return obj if count(text) <= limit else {"truncated": text[: limit * 4]}


def dispatch(tool, args, world, hardened=True):
    """Validate, execute with one retry, shape, and return outcome metadata."""
    problems = validate(tool, args)
    info = {"valid": not problems, "attempts": 0, "uncaught": False}
    if hardened and problems:
        return (
            error(
                "INVALID_ARGUMENT",
                True,
                "; ".join(problems),
                "Fix the argument and call the tool again.",
            ),
            info,
        )

    call_args = dict(args)
    if not hardened:
        call_args.pop("idempotency_key", None)

    for attempt in (1, 2):
        info["attempts"] = attempt
        try:
            raw = tool.fn(call_args, world)
            break
        except ToolTimeout:
            if attempt == 2:
                if not hardened:
                    raise
                return (
                    error(
                        "TIMEOUT",
                        True,
                        f"{tool.name} did not answer in time",
                        "Retry once with the same arguments, then escalate.",
                        2,
                    ),
                    info,
                )

    result = clip(tool.shape(raw)) if hardened else raw
    return {"ok": True, "result": result}, info
