---
tags: [architecture, simple-langgraph]
---

# Architecture Overview

## Components

- FastAPI app: serves REST endpoints and static UI.
- Static UI: tabbed browser interface for chat, workflow, graph visualization, and KPI comparison.
- WalmartGraphRAG: LangGraph workflow for retrieval and generation.
- RagBenchmark: local Simple RAG vs GraphRAG benchmark pipeline.
- Data files: structured retail graph JSON and synthetic PDF corpus.

## High-level flow

```mermaid
flowchart LR
  UI[Browser UI] --> API[FastAPI app]
  API --> RAG[WalmartGraphRAG]
  API --> Bench[RagBenchmark]
  RAG --> KG[walmart_retail.json]
  Bench --> PDF[walmart_retail_220_pages.pdf]
  Bench --> Vector[Local in-memory vector index]
  RAG --> Gen{Generation enabled?}
  Gen -->|yes| OpenAI[OpenAI chat model]
  Gen -->|no| Local[Local extractive / disabled response]
```

## Key implementation files

- `app.py`: FastAPI routes and static file serving.
- `graphrag.py`: LangGraph retrieval and generation path.
- `rag_benchmark.py`: local benchmark and vector-search prototype.
- `static/app.js`: UI behavior.
- `load-tests/`: k6 and JMeter load-test plans.

