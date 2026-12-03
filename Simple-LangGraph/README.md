# Simple Walmart GraphRAG

A small local GraphRAG demo built with **LangChain**, **LangGraph**, and **FastAPI**. It uses sample Walmart-style retail data for stores, products, suppliers, promotions, distribution centers, and replenishment issues.

The UI has four tabs:

1. **Conversational** - ask GraphRAG questions over the Walmart retail graph.
2. **Langflow workflow** - inspect the full RAG/GraphRAG workflow with data sources, models, indexes, evaluation, and serving blocks.
3. **Spherical KB graph** - view the entire synthetic KB as rotating spherical nodes and edges.
4. **KPI comparison** - compare Simple RAG and GraphRAG against word error rate, accuracy, recall, throughput, and latency.

The conversational GraphRAG path calls the real OpenAI API when `.env` contains a real `OPENAI_API_KEY` and `USE_OPENAI=true`. The KPI comparison remains local-only so repeated benchmark runs do not consume API quota.

## Project structure

```text
Simple-LangGraph/
  app.py                  # FastAPI app and API routes
  graphrag.py             # LangGraph retrieval and generation workflow
  rag_benchmark.py        # Local Simple RAG vs GraphRAG benchmark pipeline
  data/walmart_retail.json# Sample retail graph data
  data/walmart_retail_220_pages.pdf # Generated 220-page synthetic PDF corpus
  static/                 # Tabbed browser UI and spherical graph renderer
  requirements.txt        # Python dependencies
  .env                    # Local configuration
```

## Setup

From the repository root:

```powershell
cd "C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Simple-LangGraph"
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configure `.env` for real OpenAI calls:

```dotenv
OPENAI_API_KEY=your-real-openai-api-key
OPENAI_MODEL=gpt-5.6-luna
USE_OPENAI=true
APP_HOST=127.0.0.1
APP_PORT=8000
```

To temporarily test without hosted calls, set `USE_OPENAI=false` and restart the server.

## Run locally

```powershell
cd "C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Simple-LangGraph"
..\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open the UI:

```text
http://127.0.0.1:8000
```

Confirm the app is using the real API:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/health -Method Get
```

The `model` field should show `OpenAI API - gpt-5.6-luna` when `.env` has a real key and `USE_OPENAI=true`.

## Example questions

- Why are strawberries at risk this weekend?
- Which stores are impacted by late refrigerated trucks?
- What supplier is connected to produce stockout risk?
- How is the rollback weekend promotion connected to pickup demand?

## UI details

### 1. Conversational

Use this tab to ask natural-language retail questions. The app retrieves relevant graph entities and relationships, then sends the graph context to `OPENAI_MODEL` when `OPENAI_API_KEY` is real and `USE_OPENAI=true`. The health badge at the top of the UI shows the active generation mode.

### 2. Langflow workflow

This tab shows the full Langflow-style workflow with models and data flow:

```mermaid
flowchart LR
  pdf[220-page PDF corpus] --> chunking[Page-aware chunking]
  chunking --> tokenizer[Regex tokenization]
  tokenizer --> embed[Local hashed TF-IDF embedding model]
  embed --> vector[Local in-memory vector DB]
  kg[Retail JSON knowledge graph] --> retrieval[Graph entity retrieval]
  retrieval --> expansion[1-hop relationship expansion]
  vector --> generation[OpenAI gpt-5.6-luna generation]
  expansion --> generation
  generation --> eval[KPI evaluator]
  generation --> ui[FastAPI UI]
  eval --> ui
```

The visual cards show each block's category and model/implementation, including:

- `walmart_retail_220_pages.pdf` as the PDF corpus.
- `walmart_retail.json` as the structured retail knowledge graph.
- Local hashed TF-IDF embeddings for the lightweight benchmark pipeline.
- Local in-memory cosine vector index.
- `gpt-5.6-luna` as the OpenAI chat model when `USE_OPENAI=true`.

Runtime test toggles:

- **Graph Entity Retrieval** - disables entity retrieval when turned off.
- **Relationship Expansion** - disables connected-node and path expansion when turned off.
- **Answer Generation** - disables the LLM/local generation block when turned off.

Use **Test with current toggles** to run the current question through the selected blocks.

### 3. Spherical KB graph

This tab renders the full knowledge base as a rotating spherical graph. It includes:

- Structured retail KG nodes from [walmart_retail.json](./data/walmart_retail.json).
- All 220 synthetic PDF page nodes from [walmart_retail_220_pages.pdf](./data/walmart_retail_220_pages.pdf).
- Indexed chunk nodes generated from the PDF.
- Edges for KG relationships, page-to-entity mentions, and page-to-chunk containment.

Use the stats cards below the canvas to confirm node count, edge count, PDF pages, chunks, and KG entities. Drag the canvas to rotate manually or use **Reset view**.

### 4. KPI comparison

This tab compares **Simple RAG** and **GraphRAG** over a generated Walmart retail PDF corpus with at least 200 pages. It reports:

- **Word error rate** - lower is better.
- **Accuracy** - expected answer term coverage, higher is better.
- **Recall** - expected term coverage in retrieved context, higher is better.
- **Throughput** - queries per second, higher is better.
- **Latency** - per-query response time in milliseconds, lower is better.

The comparison uses only local lightweight components for quick prototyping.

## Check the synthetic data

The app generates and reads [walmart_retail_220_pages.pdf](./data/walmart_retail_220_pages.pdf), a 220-page synthetic Walmart retail PDF corpus. Use these endpoints to inspect it:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/pipeline -Method Get
```

This returns the source PDF path, page count, chunk count, and selected RAG steps.

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/synthetic-data -Method Get
```

This returns sample page previews and chunk previews without dumping the whole PDF.

## Selected RAG pipeline for Walmart retail PDF data

| Step | Selection | Reason |
| --- | --- | --- |
| Datatype | Synthetic Walmart retail PDF corpus | Matches document-heavy retail operations manuals, reports, and SOP data. |
| Chunking | Page-aware sliding windows | Keeps page context while producing small chunks for quick retrieval. |
| Tokenization | Regex lowercase word tokens | Fast, deterministic, and offline. |
| Embedding | Local hashed TF-IDF vectors | Lightweight open-source-compatible baseline with no hosted model calls. |
| Indexing | Cosine similarity over normalized vectors | Simple and fast for prototype top-k retrieval. |
| Vector DB | Local in-memory vector store | Easy to swap later with FAISS or Chroma when persistence is needed. |

## API endpoints

- `GET /` - Browser UI
- `GET /api/health` - App health and configured model
- `GET /api/graph` - Raw sample graph nodes and edges
- `GET /api/workflow` - Workflow blocks and edges for the visual workflow tab
- `GET /api/pipeline` - Selected Walmart retail RAG pipeline steps and corpus stats
- `GET /api/compare` - Simple RAG vs GraphRAG KPI benchmark
- `GET /api/synthetic-data` - Synthetic PDF page and chunk previews
- `GET /api/kb-visual` - Full KB nodes and edges used by the spherical visualization
- `POST /api/chat` - Ask a GraphRAG question

Example API request:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/chat -Method Post -ContentType "application/json" -Body '{"question":"Why are strawberries at risk this weekend?"}'
```

Example request with workflow blocks disabled:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/chat -Method Post -ContentType "application/json" -Body '{"question":"Why are strawberries at risk this weekend?","disabled_blocks":["relationship_expansion","generation"]}'
```
