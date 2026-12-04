---
tags: [data, knowledge-graph]
---

# Data and Knowledge Sources

## Structured graph

- File: `data/walmart_retail.json`
- Contains stores, products, suppliers, promotions, distribution centers, and replenishment-risk entities.
- Used by graph entity retrieval and relationship expansion.

## Synthetic PDF corpus

- File: `data/walmart_retail_220_pages.pdf`
- Generated synthetic corpus used by local benchmark and visualization.
- Used to create page nodes, chunk nodes, and local vector-search context.

## Benchmark questions

Located in `rag_benchmark.py` as static benchmark cases with reference answers and expected terms.

## Data policy

- Data is synthetic training data.
- Do not commit or print `.env` secrets.
- Hosted generation is optional and should be disabled during high-volume load tests unless a rate/cost plan is explicit.

