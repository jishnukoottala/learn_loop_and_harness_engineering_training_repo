---
title: Architecture
tags: [architecture, components]
---

# Architecture

## Data-to-answer path

1. `app.synth` produces CSV, JSON, and TXT records with a fixed seed.
2. `app.kb` maps records to LangChain `Document`s, chunks text, fits local embeddings, indexes chunks in FAISS, and builds a typed NetworkX `MultiDiGraph`.
3. `app.workflow` runs the question through 11 LangGraph nodes. FAISS results and graph facts are reranked and combined into cited context.
4. Dashboard questions can pass the deterministic draft through optional LLM governance using the configured model, default `gpt-5.6-luna`, while checks and drills remain deterministic by default.
5. `app.harness` provides redaction, injection detection, output filtering, step traces, and timing. `app.tools` exposes six local MCP-shaped tools.
6. `app.mcp_server` exposes the same tools over a stdio JSON-RPC MCP-style loop.
7. `app.engine` validates configuration, serves questions, records evidence, and computes quality labels through [[KPI Contract]].
8. `app.server` provides a loopback-only standard-library HTTP API; `web/index.html` renders the six dashboard tabs.

## Two retrieval channels

- **Vector channel:** TF-IDF with LSA/SVD or a hashing vectorizer, normalized embeddings, and FAISS similarity search.
- **Graph channel:** whole-word entity aliases seed a bounded breadth-first traversal; relation filters constrain which facts are returned.
- **Fusion:** vector similarity and graph proximity are combined by `alpha_vector`, then passed to a deterministic answer writer, optional dashboard LLM governance, and verifier.

## Important runtime boundaries

- Core checks and drills do not call external services. Dashboard asks call an OpenAI-compatible endpoint only when `llm_enabled` is on and `OPENAI_API_KEY` is present in `.env` or the environment.
- FAISS, scikit-learn, NetworkX, and LangGraph operate locally.
- The HTTP server binds to `127.0.0.1`; it is not authenticated or intended for remote access.
- Synthetic contact details exist only in fake review text so PII controls can be exercised.

See [[Workflow]], [[Harness and Tools]], and [[Data Dictionary]].
