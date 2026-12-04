---
title: Knowledge Base
tags: [retrieval, embeddings, graph]
---

# Knowledge Base

## Inputs and representation

[[Data Dictionary]] lists the nine generated files. Four structured CSVs hold products, stores, suppliers, and inventory; shipments are semi-structured JSON; incidents, reviews, notes, and policies are text records.

Each record becomes a LangChain document with a stable record ID, source file, data type, entity IDs, and freshness marker. Chunking is configurable: `recursive`, `sentence`, or `record`.

## Embeddings and search

- Tokenization lowercases text, preserves IDs like `SKU-10001`, and removes common stop words.
- LSA mode fits TF-IDF and TruncatedSVD to local document text; hashing mode uses a fixed-dimensional HashingVectorizer.
- Document vectors are normalized and indexed by FAISS. A keyword/vectorizer fallback is used during a simulated vector outage.
- `embedding_probe()` searches for chunk 5's own text as a simple index-health check.

## Graph model

Nodes are `category`, `supplier`, `store`, `product`, `shipment`, `incident`, `review`, `policy`, and `note`. Main relations include `IN_CATEGORY`, `SUPPLIED_BY`, `STOCKS`, `AFFECTS`, `CARRIES`, `TO_STORE`, `FROM_SUPPLIER`, `CAUSED_BY`, and `ABOUT`.

Entity linking scans longest aliases first, avoids substring matches inside other words, and caps ambiguous aliases. Traversal is breadth-first and can filter by relation, cap nodes/links, and hide fresh records for a stale-data drill.

## Scale

`dataset_scale=1` creates a few hundred nodes. `dataset_scale=20` yields about 5,856 nodes and is the visualization scorecard target. Use the Knowledge Base tab to scale up and then return to scale 1 for quick iteration.

See [[Architecture]] and [[Runbook]].
