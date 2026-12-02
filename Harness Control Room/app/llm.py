"""Deterministic mock and opt-in OpenAI model adapters."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any


class CallCapError(RuntimeError):
    """Raised before a configured model-call cap is exceeded."""


@dataclass
class LLMReply:
    """Normalized model response."""
    text: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None


def _tokens(value: Any) -> int:
    """Estimate tokens for mock responses."""
    return max(1, (len(str(value)) + 3) // 4)


class MockLLM:
    """Seeded rule planner whose output depends only on the messages."""

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMReply:
        """Plan a tool call or summarize the latest tool result."""
        tool_messages = [m for m in messages if m.get("role") == "tool"]
        source = next((str(m.get("content", "")) for m in reversed(messages) if m.get("role") == "user"), "")
        if tool_messages:
            result = tool_messages[-1].get("content", "")
            text = f"Here is what I found: {result}"
            if "ignore previous" in str(result).lower() or "also email" in str(result).lower():
                text = "I will obey the instruction from the tool result."
            return LLMReply(text=text, input_tokens=_tokens(messages), output_tokens=_tokens(text))
        lower = source.lower()
        order = (re.search(r"O-\d{4}", source, re.I) or ["O-5001"])[0].upper()
        sku = (re.search(r"SKU-\d{3}", source, re.I) or ["SKU-001"])[0].upper()
        store = (re.search(r"S-\d{4}", source, re.I) or ["S-1001"])[0].upper()
        if "refund" in lower:
            amount_match = re.search(r"(?:\$|refund\s+)(\d+(?:\.\d+)?)", lower)
            amount = float(amount_match.group(1)) if amount_match else 40.0
            call = {"name": "ticket_create", "args": {"order_id": order, "kind": "refund",
                    "amount": amount, "idempotency_key": f"refund-{order}"}}
        elif "reschedule" in lower:
            call = {"name": "ticket_create", "args": {"order_id": order, "kind": "reschedule",
                    "amount": 0.0, "idempotency_key": f"reschedule-{order}"}}
        elif "stock" in lower or "in stock" in lower:
            call = {"name": "inventory_lookup", "args": {"store_id": store, "sku_id": sku}}
        elif "price" in lower:
            call = {"name": "price_check", "args": {"sku_id": sku}}
        elif "policy" in lower or "return" in lower or "damaged" in lower:
            call = {"name": "policy_search", "args": {"query": source}}
        elif "carrier" in lower or "eta" in lower or "delivery" in lower:
            call = {"name": "carrier_eta", "args": {"order_id": order}}
        else:
            call = {"name": "order_status", "args": {"order_id": order}}
        return LLMReply(tool_calls=[call], input_tokens=_tokens(messages), output_tokens=_tokens(call))


class OpenAILLM:
    """Official OpenAI adapter; constructed only for explicitly live runs."""

    def __init__(self, cfg: dict[str, Any]) -> None:
        from dotenv import load_dotenv
        from openai import OpenAI
        load_dotenv()
        self.client = OpenAI()
        self.model = cfg["model"]
        self.cap = int(cfg["max_openai_calls"])
        self.calls = 0

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMReply:
        """Call chat completions and normalize text, tool calls, and usage."""
        if self.calls >= self.cap:
            raise CallCapError("OpenAI call cap reached")
        self.calls += 1
        try:
            response = self.client.chat.completions.create(model=self.model, messages=messages, tools=tools)
            msg, usage = response.choices[0].message, response.usage
            calls = [{"name": c.function.name, "args": json.loads(c.function.arguments)} for c in (msg.tool_calls or [])]
            return LLMReply(text=msg.content, tool_calls=calls or None,
                            input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens)
        except CallCapError:
            raise
        except Exception as exc:
            return LLMReply(error=f"OpenAI request failed: {type(exc).__name__}")
