---
tags: [graphrag, workflow]
---

# GraphRAG Workflow

## Runtime blocks

1. Graph entity retrieval ranks nodes from the structured retail graph.
2. Relationship expansion adds directly connected nodes and path evidence.
3. Answer generation either calls the configured OpenAI model or uses a local fallback.

## Toggleable blocks

- `retrieval`
- `relationship_expansion`
- `generation`

## Load-testing-safe mode

For high-volume local load testing, call `/api/chat` with:

```json
{
  "question": "Why are strawberries at risk this weekend?",
  "disabled_blocks": ["generation"]
}
```

This keeps retrieval and graph evidence active while avoiding hosted LLM calls.

