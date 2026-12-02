# Harness and Loop Engineering Learning Repo

This repository is a hands-on learning workspace for practicing **harness engineering** and **loop engineering** patterns for agentic AI systems. It is intentionally structured as a set of labs and case studies that demonstrate how to wrap model calls, tools, workflows and dashboards with measurable safety, reliability and observability controls.

Reference GitHub repository: [SalurSP/Walmart](https://github.com/SalurSP/Walmart/tree/main)

This local repository is the **learning repo** used to explore and implement the concepts from the reference material. All data in the exercises is synthetic and intended for training only.

## What this repo teaches

- **Harness engineering**: guardrails, tool gateways, timeouts, retries, circuit breakers, idempotency, approval gates and audit traces around agents and tools.
- **Loop engineering**: synchronous, asynchronous and federated execution patterns with partial results, timeout behavior and coordination across independent nodes.
- **Observability**: live metrics, traces, KPI contracts, dashboards and run-all-checks workflows.
- **Model safety**: mock and OpenAI-backed modes, call caps, context budgets and prompt-injection handling.
- **Operational decision-making**: using KPI evidence to compare modes, scenarios and model/tool behaviors.

## Repository layout

```text
Harness_and_Loop_Engineering/
├── Harness Control Room/       # Main FastAPI dashboard and harness engineering case study
├── Day3/sync_async/            # Sync, async and federated flow lab
├── Day2_case1/                 # Earlier Day 2 case study artifacts
├── lab2/                       # Loop/harness lab outputs and runs
├── Walmart/                    # Source case-study documents and handouts
├── .venv/                      # Local Python virtual environment
└── README.md                   # This overview
```

## Main project: Harness Control Room

The [Harness Control Room](<./Harness Control Room>) project is a live dashboard over a synthetic Walmart customer-operations agent. It includes:

- FastAPI backend and live Server-Sent Events stream.
- Plain HTML/CSS/JavaScript dashboard with no external libraries.
- Synthetic tools for inventory, orders, carrier ETA, pricing, policy search and ticket creation.
- Mock and OpenAI model adapters.
- Tool gateway with allow-listing, schemas, timeout handling, retries, circuit breaker, idempotency and approval gates.
- Input and output guards for PII, prompt injection and unsafe promises.
- Trace logging and KPI calculation.
- Flow mode dropdown for synchronous, asynchronous and federated execution.
- Run-all-checks endpoint that validates core protection drills.

### Start the Control Room

From PowerShell:

```powershell
Set-Location 'C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Harness Control Room'
c:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Then open:

```text
http://localhost:8000
```

Use the dashboard **Start** button to begin simulated traffic. Use **Pause** or `Ctrl+C` in the terminal to stop activity.

### Run Control Room tests

```powershell
Set-Location 'C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Harness Control Room'
c:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe -m pytest -q
```

## Day 3 flow lab: sync, async and federated

The [Day3/sync_async](<./Day3/sync_async>) lab compares execution styles using only the Python standard library:

- **Synchronous**: tool calls run one after another.
- **Asynchronous**: independent calls run together with per-call timeout handling.
- **Federated**: regional nodes keep private raw data and return only summaries.

Run all flows:

```powershell
Set-Location 'C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Day3\sync_async'
c:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe flows_lab.py all
```

Run checks:

```powershell
c:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe flows_lab.py check
```

## Key concepts demonstrated

| Concept | Where to look |
| --- | --- |
| KPI contract and verdicts | [Harness Control Room/docs/KPI_CONTRACT.md](<./Harness Control Room/docs/KPI_CONTRACT.md>) |
| Architecture notes | [Harness Control Room/docs/ARCHITECTURE.md](<./Harness Control Room/docs/ARCHITECTURE.md>) |
| Workflow diagram | [Harness Control Room/HARNESS_WORKFLOW.md](<./Harness Control Room/HARNESS_WORKFLOW.md>) |
| Dashboard UI | [Harness Control Room/web](<./Harness Control Room/web>) |
| Tool gateway | [Harness Control Room/app/gateway.py](<./Harness Control Room/app/gateway.py>) |
| Guardrails | [Harness Control Room/app/guards.py](<./Harness Control Room/app/guards.py>) |
| Flow modes | [Harness Control Room/app/flow_modes.py](<./Harness Control Room/app/flow_modes.py>) |
| Sync/async/federated lab | [Day3/sync_async/flows_lab.py](<./Day3/sync_async/flows_lab.py>) |

## Notes on secrets and data

- Do not commit or print `.env`.
- `.env.example` is safe to use as a template.
- Synthetic data is used throughout the labs.
- OpenAI mode is optional; mock mode is sufficient for most local learning and tests.

## Reference

Use the GitHub repository below as the external reference point for the Walmart learning material:

[https://github.com/SalurSP/Walmart/tree/main](https://github.com/SalurSP/Walmart/tree/main)

This repository is the working learning environment where the harness engineering and loop engineering exercises are implemented, modified and tested locally.