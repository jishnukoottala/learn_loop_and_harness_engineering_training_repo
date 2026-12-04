"""Optional LLM governance for dashboard answers.

The lab remains deterministic for checks and drills. When enabled for dashboard
questions and an OpenAI-compatible key is available, this module asks the
configured model to rewrite only from retrieved evidence and existing citations.
"""

import json
import os
import urllib.error
import urllib.request

from app.kb import ROOT

OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"


def _env_values():
    values = dict(os.environ)
    env_path = os.path.join(ROOT, ".env")
    if not os.path.exists(env_path):
        return values
    with open(env_path, encoding="utf-8") as stream:
        for raw in stream:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    return values


def _extract_text(payload):
    if isinstance(payload.get("output_text"), str):
        return payload["output_text"]
    parts = []
    for item in payload.get("output", []) or []:
        for content in item.get("content", []) or []:
            text = content.get("text")
            if isinstance(text, str):
                parts.append(text)
    return "\n".join(parts).strip()


def should_govern(cfg, kind):
    if not cfg.get("llm_enabled"):
        return False
    apply_to = cfg.get("llm_apply_to", "dashboard")
    return apply_to == "all" or (apply_to == "dashboard" and kind == "user")


def govern(question, context, draft_answer, citations, cfg):
    """Return an LLM-governed answer payload or an explicit unavailable/error result."""
    env = _env_values()
    api_key = env.get("OPENAI_API_KEY", "").strip()
    model = (env.get("LLM_MODEL") or cfg.get("llm_model", "gpt-5.6-luna")).strip()
    if not api_key:
        return {"used": False, "model": model, "error": "OPENAI_API_KEY is not set in the project .env or environment"}

    evidence = [
        {"id": item["id"], "kind": item["kind"], "text": item["text"][:1200]}
        for item in context[: cfg.get("max_context", 8)]
    ]
    prompt = {
        "task": "Rewrite the retail assistant answer using only the evidence. Keep the same factual meaning unless evidence supports a clearer answer.",
        "rules": [
            "Use only evidence included below.",
            "Preserve or reduce the citation ids; do not invent citation ids.",
            "If the evidence is insufficient, say so instead of guessing.",
            "Return strict JSON with keys answer and citations.",
        ],
        "question": question,
        "draft_answer": draft_answer,
        "draft_citations": citations,
        "evidence": evidence,
    }
    body = json.dumps({"model": model, "input": json.dumps(prompt, ensure_ascii=False), "temperature": 0}).encode("utf-8")
    request = urllib.request.Request(
        OPENAI_RESPONSES_URL,
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=cfg.get("llm_timeout_s", 25)) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        return {"used": False, "model": model, "error": f"OpenAI HTTP {exc.code}: {detail}"}
    except Exception as exc:
        return {"used": False, "model": model, "error": f"{type(exc).__name__}: {exc}"}

    text = _extract_text(payload)
    try:
        governed = json.loads(text)
    except json.JSONDecodeError:
        return {"used": False, "model": model, "error": "model did not return strict JSON"}

    allowed = {item["id"] for item in context}
    governed_citations = governed.get("citations") or []
    if not isinstance(governed.get("answer"), str) or not isinstance(governed_citations, list):
        return {"used": False, "model": model, "error": "model JSON must contain answer and citations"}
    if any(citation not in allowed for citation in governed_citations):
        return {"used": False, "model": model, "error": "model returned citations outside retrieved evidence"}
    return {"used": True, "model": model, "answer": governed["answer"].strip(), "citations": governed_citations}
