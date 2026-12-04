---
tags: [moc, graphrag]
---

# GraphRAG System MOC

## Retrieval and generation path

- [[20-Project-Knowledge/GraphRAG Workflow|GraphRAG Workflow]]
- [[20-Project-Knowledge/Data and Knowledge Sources|Data and Knowledge Sources]]
- [[20-Project-Knowledge/API Surface|API Surface]]

## Key concepts

- Graph entity retrieval
- 1-hop relationship expansion
- Optional answer generation
- Local extractive fallback
- Local benchmark comparison for Simple RAG vs GraphRAG

## Open questions

- What target latency SLO should production use when real LLM generation is enabled?
- Should graph retrieval and PDF/vector retrieval be split into independently scalable services?
- What caching policy is acceptable for repeated GraphRAG questions?

