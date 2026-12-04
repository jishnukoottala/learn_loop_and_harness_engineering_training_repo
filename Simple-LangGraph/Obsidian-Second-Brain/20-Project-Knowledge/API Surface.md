---
tags: [api, fastapi]
---

# API Surface

## UI

- `GET /` returns the browser UI.

## Health and metadata

- `GET /api/health` returns status and active generation mode.
- `GET /api/workflow` returns the workflow card model for the UI.
- `GET /api/pipeline` returns benchmark pipeline details.

## Graph and knowledge data

- `GET /api/graph` returns raw structured graph nodes and edges.
- `GET /api/kb-visual` returns graph, PDF page, and chunk nodes for spherical visualization.
- `GET /api/synthetic-data` returns previews of generated PDF pages and chunks.

## Evaluation

- `GET /api/compare` runs local Simple RAG vs GraphRAG KPI comparison.

## Chat

- `POST /api/chat` accepts:

```json
{
  "question": "Why are strawberries at risk this weekend?",
  "disabled_blocks": ["generation"]
}
```

Use `disabled_blocks: ["generation"]` for high-volume local load testing to avoid hosted LLM quota usage.

