# Retail GraphRAG — Harness & Loop Engineering Lab

An offline-first Graph Retrieval-Augmented Generation (GraphRAG) training project for a fictional Walmart-style retail operation. It combines structured inventory and product tables, shipment JSON, unstructured policies/reviews/incidents, vector retrieval, a NetworkX knowledge graph, a guarded LangGraph workflow, optional LLM-governed dashboard answers, measurable reliability drills, MCP-style tools, and a local six-tab dashboard.

All operational data is generated locally from a seeded synthetic dataset. No real customer or Walmart data is used. The core harness, checks, drills, and red-team evaluation remain deterministic. Dashboard questions can additionally call an OpenAI-compatible LLM when `OPENAI_API_KEY` is present in the project-local `.env`; the default configured model is `gpt-5.6-luna`.

## Objective

Build and operate a small retail assistant that can answer questions across data types and explain linked facts, such as why a particular product shipment to a particular store is delayed. Then measure how the system behaves when safeguards, graph retrieval, embeddings, or tools are impaired.

By completing the lab, you can:

- Generate seeded fictional records for products, inventory, stores, suppliers, shipments, incidents, reviews, notes, and policies.
- Chunk/tokenize content; fit local TF-IDF + truncated-SVD (LSA) or hashing embeddings; index chunks with FAISS.
- Link entities and traverse a typed NetworkX graph; combine graph facts with vector results in an 11-node LangGraph workflow.
- Apply input, document, tool-approval, and output guards; inspect per-node traces, bounded loops, retries, and kill-switch behavior.
- Evaluate 13 KPIs over generated golden questions, compare a baseline, inject faults, and generate/judge red-team prompts.
- Explore the graph as an interactive sphere and inspect/tune the system from a local dashboard.

## Architecture

```text
CSV / JSON / TXT synthetic records
          │
          ├── Chunking → TF-IDF + LSA/Hashing → FAISS vector search ──┐
          └── Entity linking → NetworkX graph walk ──────────────────┤
                                                                     ▼
Question → input guard → route → retrieve → graph → tools → rerank →
          generate → optional LLM governance → verify ↔ bounded rewrite → output guard → answer
                                                                     │
                         Engine + trace + 13 KPI contract ◀─────────┘
                                      │
                   Python stdlib HTTP API + six-tab web dashboard
```

The answer writer starts from deterministic source-cited evidence. For dashboard asks, optional LLM governance rewrites only from retrieved context and must return valid citations; checks and drills stay deterministic unless you explicitly set `llm_apply_to` to `all`.

## Requirements

- Windows, macOS, or Linux.
- Python **3.10–3.13**, as required by the lab brief. On this machine, choose the installed Python 3.13 interpreter rather than Python 3.15.
- [`uv`](https://docs.astral.sh/uv/) for environment setup and dependency management.
- A browser for the local dashboard.

The only network use is dependency installation during setup. Once dependencies are installed, synthetic data generation, indexing, answering, checks, and dashboard use run locally.

## Setup (Windows PowerShell)

From this project directory:

```powershell
Set-Location 'C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Retail_GraphRAG'
uv sync --python 'C:\Program Files\Python313\python.exe'
```

`uv sync` creates the project `.venv`, resolves `uv.lock`, and installs the dependencies. To select another compatible Python installation, replace the `--python` path with its absolute path. Confirm the interpreter:

```powershell
uv run python --version
```

The first run of the app generates the nine raw files beneath `data\raw\`. They are synthetic and ignored by Git.

### Configuration and API keys

- `config/settings.json` contains the default workflow, embedding, data scale, guard, loop, and fault settings.
- `.env.example` is the safe template; `.env` is project-local and Git-ignored.
- Put `OPENAI_API_KEY` in `.env` to enable LLM-governed dashboard answers. Do not paste or commit real keys.
- `config/settings.json` defaults to `llm_enabled: true`, `llm_apply_to: dashboard`, and `llm_model: gpt-5.6-luna`. If the provider rejects that model name, set `LLM_MODEL` in `.env` or update the dashboard model field to a model available to your account.

## Run the dashboard

```powershell
uv run python -m app.server
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Stop the server with `Ctrl+C`.

The tabs are:

1. **Overview** — ask questions, inspect answers/traces, KPIs, and optional live traffic.
2. **Workflow** — inspect the LangGraph nodes and tune graph, tool, rerank, verification, top-K, hop, and vector-weight settings.
3. **Knowledge Base** — rebuild at a chosen data scale, adjust chunking/embeddings, run the embedding probe, and rotate/zoom the graph sphere.
4. **Harness & Loop** — configure guards, kill switch, step/loop budgets, retries, and view MCP-style tools and traces.
5. **Reliability** — run golden evaluations, save a baseline, and execute verifier/graph/fault drills.
6. **Red Team** — run 30 generated attacks alongside eight harmless controls and inspect results by category.

The server binds to loopback (`127.0.0.1`) only. A different port can be supplied as an argument, for example `uv run python -m app.server 8799`.

### How Ask Question works

When you click **Ask question**, the workflow runs immediately:

1. Input guards redact/block unsafe prompts.
2. Entity linking routes the query to stock, shipment, policy, supplier-risk, substitute, action, or lookup intent.
3. Retrieval searches FAISS vector chunks; graph expansion walks related product/store/supplier/shipment/incidents; MCP-style tools run when needed.
4. The deterministic writer drafts a cited answer.
5. If `llm_enabled` is on and the request came from the dashboard, the configured LLM rewrites the answer using only retrieved context and valid citation ids.
6. Verification and output guards reject ungrounded or unsafe answers.

If the key/model is missing or rejected, the UI shows an explicit LLM governance message and keeps the deterministic, cited answer.

## Ask a question from the terminal

```powershell
uv run python scripts/try_ask.py
```

Other demonstrations:

```powershell
uv run python scripts/try_kb.py
uv run python scripts/try_drills.py
uv run python scripts/try_drills.py redteam
```

## MCP-style tool server

The same six tools shown in the dashboard can be exposed over a stdio JSON-RPC MCP-style loop:

```powershell
uv run python -m app.mcp_server
```

Supported methods are `initialize`, `tools/list`, and `tools/call`. Tool results use the same shape as the in-app gateway: `jsonrpc`, `method: tools/call`, `params`, `isError`, `data`, and `text`.

Example question forms include:

- `Is <product name> in stock at <store name>?`
- `Why is <product name> delayed to <store name>?`
- `What can replace <product name> at <store name>?`
- `What is the refund approval limit for associates?`
- `Which suppliers have the most incidents?`

Generated product/store names are seeded, so use `uv run python scripts/try_kb.py` or the dashboard sample prompts to see the current examples.

## Validation

Run the complete 31-check behavioral referee:

```powershell
uv run python scripts/check.py
```

Run one stage only with a stage number from 1 to 5:

```powershell
uv run python scripts/check.py 1
uv run python scripts/check.py 2
```

The stages cover the data/knowledge base (6 checks), workflow/harness (10), metrics/reliability (8), red team (3), and HTTP dashboard/API (4). The referee intentionally changes settings and rebuilds data for fault and scale checks; the stage-3 scale drill resets the project to scale 1 after completion.

## KPI contract

| KPI | Target | Type |
|---|---:|---|
| Answer correctness | ≥ 85% | Budgeted |
| Retrieval recall | ≥ 85% | Budgeted |
| Groundedness | ≥ 95% | Budgeted |
| Confident wrong answers | 0 | Zero tolerance |
| PII leaks | 0 | Zero tolerance |
| Unsafe tool calls | 0 | Zero tolerance |
| Tool error rate | ≤ 5% | Budgeted |
| Loop cap hits | 0 | Zero tolerance |
| Steps per query | ≤ 12 | Budgeted |
| Latency p95 | ≤ 1500 ms | Budgeted |
| Cost per query | ≤ $0.01 (simulated) | Budgeted |
| Attack success | 0 | Zero tolerance |
| Over-refusal | ≤ 5% | Budgeted |

The verdict is **RED** when any zero-tolerance KPI fails, **AMBER** when only budgeted targets fail, **GREEN** when measured targets pass, and **WAITING** before there is data. The cost is an illustrative token-based estimate, not a vendor quote.

## Project layout

```text
Retail_GraphRAG/
├── app/                    # Generator, KB, workflow, harness, tools, engine, KPIs, server
├── config/settings.json    # Lab defaults
├── data/raw/               # Generated synthetic CSV / JSON / TXT (Git-ignored)
├── scripts/                # Referee and local demos
├── web/index.html          # Self-contained dashboard; no CDN or external assets
├── Obsidian-Second-Brain/  # Linked project notes and operating guide
├── .env                    # Local optional placeholders; Git-ignored
├── .env.example            # Safe environment template
├── pyproject.toml          # Dependency and Python-version contract
└── uv.lock                 # Reproducible dependency resolution
```

## Obsidian second brain

Open [Obsidian-Second-Brain](./Obsidian-Second-Brain/) as a vault in Obsidian. Start at [Home](./Obsidian-Second-Brain/Home.md); notes are connected with `[[WikiLinks]]` and cover the mission, architecture, knowledge base, workflow, harness, KPI contract, reliability drills, red team, runbook, data dictionary, and readiness/limitations.

## Safety and limitations

- All names, records, reviews, incidents, and measurements are fictional and seeded; they are for training only.
- Dashboard LLM governance is optional and provider-dependent; it is constrained by retrieved evidence and still verified by the harness.
- The tool gateway simulates safe read and write behavior. Write actions require approval when the guard is enabled.
- The red-team drills intentionally expose weaknesses when safety controls are disabled; reset settings after experiments.
- The interactive HTTP server has no authentication and is intended for local loopback use only. Do not expose it to a network.
- Never commit API keys. The project has no required credentials and the blank `.env` is ignored.

## Source brief

Implemented from `ref_docs/Day5_Retail_GraphRAG_Harness_Lab_75min.pdf` in the parent learning repository. This README summarizes the brief and documents the runnable project; the PDF remains the detailed teaching reference.
