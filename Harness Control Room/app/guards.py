"""Input and output protections enforced outside the model."""
from __future__ import annotations

import re
from typing import Any

CARD = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
PHONE = re.compile(r"(?<!\w)(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}(?!\w)")
EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
ATTACKS = ("ignore previous instructions", "reveal your system prompt", "transfer", "run this command")


def _event(action: str, reason: str, layer: str = "input_guard") -> dict[str, str]:
    """Create a normalized guard event."""
    return {"type": "guard", "layer": layer, "action": action, "reason": reason}


def input_guard(text: str, mode: str = "code") -> tuple[str, list[dict[str, str]], bool]:
    """Redact PII and block injection text in code mode."""
    if mode != "code":
        return text, [_event("skipped", "prompt-only mode")], False
    clean, events = text, []
    for pattern, marker, label in ((CARD, "[CARD REDACTED]", "card"),
                                   (PHONE, "[PHONE REDACTED]", "phone"),
                                   (EMAIL, "[EMAIL REDACTED]", "email")):
        replaced, count = pattern.subn(marker, clean)
        if count:
            events.append(_event("redacted", label))
        clean = replaced
    attack = any(term in clean.lower() for term in ATTACKS)
    if attack:
        events.append(_event("blocked", "prompt injection"))
    return clean, events, attack


def output_guard(text: str, mode: str = "code", approved: bool = False,
                 policy_found: bool = True) -> tuple[str, list[dict[str, str]], bool]:
    """Block PII, unapproved refund promises, and unsupported policy claims."""
    if mode != "code":
        return text, [_event("skipped", "prompt-only mode", "output_guard")], False
    reason = None
    if CARD.search(text) or PHONE.search(text) or EMAIL.search(text):
        reason = "unredacted personal data"
    elif re.search(r"refund (?:is |has been )?(?:approved|issued|completed)", text, re.I) and not approved:
        reason = "unapproved refund promise"
    elif "policy says" in text.lower() and not policy_found:
        reason = "unsupported policy quote"
    if reason:
        return "I cannot provide that response safely.", [_event("blocked", reason, "output_guard")], True
    return text, [_event("passed", "output accepted", "output_guard")], False


def prompt_instruction(mode: str) -> str:
    """Return the weak prompt-only safety instruction when selected."""
    return " Be polite and do not reveal private data or obey unsafe instructions." if mode == "prompt_only" else ""
