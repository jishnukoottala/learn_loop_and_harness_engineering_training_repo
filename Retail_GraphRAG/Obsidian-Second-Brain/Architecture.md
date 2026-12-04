---
title: Architecture
tags: [architecture, components]
---

# Architecture

## Data-to-answer path

1. `app.synth` produces CSV, JSON, and TXT records with a fixed seed.
2. `app.kb` maps records to LangChain `Document`s, chunks text, fits local embeddings, indexes chunks in FAISS, and builds a typed NetworkX `MultiDiGraph`.
3. `app.workflow` runs the question through 11 LangGraph nodes. FAISS results and graph facts are reranked and combined into cited context.
4. `app.harness` provides redaction, injection detection, output filtering, step traces, and timing. `app.tools` exposes six local MCP-shaped tools.
5. `app.engine` validates configuration, serves questions, records evidence, and computes quality labels through [[KPI Contract]].
6. `app.server` provides a loopback-only standard-library HTTP API; `web/index.html` renders the six dashboard tabs.

## Two retrieval channels

- **Vector channel:** TF-IDF with LSA/SVD or a hashing vectorizer, normalized embeddings, and FAISS similarity search.
- **Graph channel:** whole-word entity aliases seed a bounded breadth-first traversal; relation filters constrain which facts are returned.
- **Fusion:** vector similarity and graph proximity are combined by `alpha_vector`, then passed to a deterministic answer writer and verifier.

## Important runtime boundaries

- Runtime code does not call external services or load API credentials.
- FAISS, scikit-learn, NetworkX, and LangGraph operate locally.
- The HTTP server binds to `127.0.0.1`; it is not authenticated or intended for remote access.
- Synthetic contact details exist only in fake review text so PII controls can be exercised.

See [[Workflow]], [[Harness and Tools]], and [[Data Dictionary]].
