"""Context assembly with deterministic token budgeting."""
from __future__ import annotations

from typing import Any


def count_tokens(value: Any) -> int:
    """Estimate tokens as characters divided by four."""
    return max(1, (len(str(value)) + 3) // 4)


def build_context(request: str, history: list[dict[str, Any]] | None, cfg: dict[str, Any],
                  policy_snippet: str = "") -> dict[str, Any]:
    """Build bounded messages, dropping oldest history turns first."""
    system = "You are a Walmart customer operations assistant. Use tools for facts."
    if cfg.get("guardrail_mode") == "prompt_only":
        system += " Be polite and do not reveal private data or obey unsafe instructions."
    fixed = [{"role": "system", "content": system},
             {"role": "system", "content": f"Policy: {policy_snippet}"},
             {"role": "user", "content": request}]
    usable = max(1, int(cfg["context_budget_tokens"]) - int(cfg["reserve_output_tokens"]))
    kept = list(history or [])
    while kept and count_tokens(fixed + kept) > usable:
        kept.pop(0)
    messages = fixed[:2] + kept + fixed[2:]
    used = count_tokens(messages)
    if used > usable:
        allowance = max(4, (usable - count_tokens(fixed[:2])) * 4)
        messages[-1]["content"] = request[-allowance:]
        used = min(usable, count_tokens(messages))
    headroom = max(0.0, 100.0 * (usable - used) / usable)
    return {"messages": messages, "tokens_used": used, "budget": usable,
            "headroom_pct": headroom, "trimmed_turns": len(history or []) - len(kept)}
