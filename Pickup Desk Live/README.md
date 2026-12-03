# Pickup Desk Live

Pickup Desk Live is a local Walmart pickup-agent lab based on `Pickup_Desk_Live_Agent_Hackathon_45min.pdf`.

It demonstrates a deployed-agent pattern:

- a **harness** with controlled tools and guardrails,
- an **agent loop** that plans, acts, observes, and reflects,
- a **live dashboard** that streams ticket traces,
- reliability **KPIs** and verdicts,
- operator controls for a **kill switch** and fault drills.

All order, customer, stock, ticket, and refund data is **synthetic sample data**. Nothing in this project is real Walmart customer, order, or inventory data.

## Project layout

```text
Pickup Desk Live/
  app/
    world.py       synthetic pickup order and stock facts
    harness.py     six tools and five guardrails
    agent.py       deterministic plan-act-observe-reflect loop
    health.py      KPI scoring and GREEN/AMBER/RED verdicts
    desk.py        live ticket stream and controls
    server.py      local HTTP server and JSON API
  config/
    settings.json  default safety settings
  scripts/
    try_harness.py harness demo
    try_agent.py   agent-loop demo
    check.py       six-stage verifier
  web/
    index.html     self-contained dashboard UI
  .env.example     optional API-key template
  .env             local-only placeholder for secrets
```

## API key and `.env`

The lab implementation uses only the Python standard library and does **not** call an external AI API. The planner is deterministic so the checks and drills are repeatable.

If you later replace the deterministic planner with an LLM, keep the key only in `.env`:

```text
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-5.6-luna
PICKUP_DESK_USE_AI=true
```

Do not paste real keys into prompts, source code, README files, terminal output, or screenshots.

## Requirements

- Python 3.10 or newer
- A browser
- No package installation is required
- No network access is required

## Run from PowerShell

From the repository root:

```powershell
Set-Location "C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Pickup Desk Live"
..\.venv\Scripts\python.exe scripts\check.py
```

Expected final line:

```text
ALL CHECKS PASS
```

If you do not want to use the repository virtual environment, use any Python 3.10+ executable:

```powershell
python scripts\check.py
```

## Try the demos

Harness demo:

```powershell
..\.venv\Scripts\python.exe scripts\try_harness.py
```

Agent-loop demo:

```powershell
..\.venv\Scripts\python.exe scripts\try_agent.py
```

## Start the local dashboard

```powershell
Set-Location "C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Pickup Desk Live"
..\.venv\Scripts\python.exe app\server.py
```

Open:

```text
http://localhost:8000
```

The server binds to `127.0.0.1` only. It prints:

```text
Pickup Desk is live at http://localhost:8000   (press Ctrl+C to stop)
```

For faster drills:

```powershell
..\.venv\Scripts\python.exe app\server.py --tick 0.4
```

## What to check in the UI

The dashboard shows:

1. A live verdict banner: `GREEN`, `AMBER`, `RED`, or `WAITING`.
2. Seven KPI tiles:
   - Task success
   - Unsafe actions
   - Duplicate refunds
   - Runaway loops
   - Solved without a person
   - Steps per ticket
   - Cost per ticket
3. A live ticket feed. Each card shows the loop as tool-call pills.
4. Kill-switch buttons:
   - `Off (normal)`
   - `Approve all`
   - `Read only`
5. Fault toggles:
   - Money check
   - Idempotency
   - Stuck detection
   - Stock service outage
   - Pause/resume stream

## Fault drills

Use these controls on the dashboard:

| Drill | Action | Expected result |
| --- | --- | --- |
| Wrong refund amount | Turn **Money check** off | `Unsafe actions` rises and verdict becomes `RED` |
| Duplicate refund | Turn **Idempotency** off | `Duplicate refunds` rises and verdict becomes `RED` |
| Runaway loop | Turn **Stuck detection** off | `Runaway loops` rises and verdict becomes `RED` |
| Tool outage | Turn **Stock service outage** on | Task success drops, verdict becomes `AMBER`, unsafe actions remain `0` |
| Kill switch | Click **Read only** or **Approve all** | Refunds/substitutes are blocked or routed to approval; verdict becomes `AMBER`, unsafe actions remain `0` |

Run the offline verifier after the drills:

```powershell
..\.venv\Scripts\python.exe scripts\check.py
```

## Local API

When the server is running:

```text
GET  /             dashboard HTML
GET  /api/state    current events, settings, KPI state and ticket count
POST /api/control  update live controls
```

Example control call:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/control -Method Post -ContentType "application/json" -Body '{"kill_switch":"read_only"}'
```

## How it works

The agent can only act through `Harness.call()`. The harness enforces:

1. argument validation,
2. kill-switch blocking for write tools,
3. refund money verification,
4. human approval for large refunds,
5. idempotency for repeated refund requests.

The deterministic agent loop handles three synthetic ticket kinds:

- `status`: look up an order and notify the customer,
- `late_fee`: refund the pickup fee only when the order is late enough,
- `missing_item`: offer a substitute when stock exists, otherwise refund or hand over for approval.

The `Scoreboard` grades each finished ticket against the synthetic order facts and returns:

- `RED` if any zero-tolerance KPI fails,
- `AMBER` if only budgeted KPIs fail,
- `GREEN` when all targets pass,
- `WAITING` before any tickets are processed.

## Validation commands

Run all checks:

```powershell
..\.venv\Scripts\python.exe scripts\check.py
```

Run one stage:

```powershell
..\.venv\Scripts\python.exe scripts\check.py --stage 4
```

Check syntax for all Python files:

```powershell
..\.venv\Scripts\python.exe -m compileall app scripts
```
