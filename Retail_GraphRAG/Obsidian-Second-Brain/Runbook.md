---
title: Runbook
tags: [operations, commands]
---

# Runbook

## One-time setup

From PowerShell, use the project root and an installed Python 3.10–3.13 interpreter:

```powershell
Set-Location 'C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Retail_GraphRAG'
uv sync --python 'C:\Program Files\Python313\python.exe'
```

The setup command downloads dependencies. Core checks and drills need no API credentials or network access after installation. Dashboard LLM governance uses `OPENAI_API_KEY` from the project `.env` when enabled.

## Run / inspect / validate

```powershell
uv run python -m app.server
uv run python scripts/try_ask.py
uv run python scripts/try_kb.py
uv run python scripts/check.py
uv run python scripts/check.py 3
uv run python scripts/try_drills.py redteam
uv run python -m app.mcp_server
```

Open `http://127.0.0.1:8765`. Stop the dashboard with `Ctrl+C`. The server only listens on loopback.

## Safe reset

- Use **Reset settings** in Reliability to return to the server's startup configuration and clear run records.
- Stage 3 of `scripts/check.py` restores scale 1 and all five faults off.
- If you change settings manually, return `config/settings.json` values through the UI or restart with a fresh `Engine`.
- The generated `data/raw/` folder is disposable synthetic output; changing `dataset_scale` rebuilds it.

## Troubleshooting

- Python version rejected by `uv`: select Python 3.10–3.13 explicitly with `uv sync --python <absolute-path>`.
- Missing/failed package: verify the compatible Python interpreter and rerun `uv sync` after checking the error. The runtime itself does not fetch models.
- LLM governance warning in the dashboard: confirm `.env` contains `OPENAI_API_KEY`, and change `LLM_MODEL` or the dashboard model field if `gpt-5.6-luna` is not available to the provider account.
- Dashboard cannot connect: start `uv run python -m app.server` from the project folder and keep that terminal open.
- Dashboard/API port busy: pass another loopback port, for example `uv run python -m app.server 8799`.
- Referee failure: run the failing stage, capture the exact output, and inspect related KPI records; do not disable a guard to hide a failing check.

See [[Project Brief]], [[Architecture]], and [[Readiness and Limits]].
