# Late Order Resolver

Late Order Resolver is a standard-library Python project for the Day 3 loop-engineering case study. It simulates a customer-support agent that handles late-order questions, refunds delivery fees when allowed, offers replacements when store stock exists, and hands risky or blocked cases to a person.

All orders, stores, carriers, policies, and customer cases are synthetic. The project does not use a server, network calls, API keys, external packages, or `.env` files.

## Project contents

- [world.py](./world.py): synthetic orders, policies, stores, stock levels, and 16 test cases.
- [tools.py](./tools.py): guarded tool calls for order lookup, carrier status, policy lookup, ticket creation, and store stock.
- [agent.py](./agent.py): loop controller, planner, safety stops, money check, and grading logic.
- [run_cases.py](./run_cases.py): command-line runner, KPI scorecard, HTML report, and regression checks.
- [try_tools.py](./try_tools.py): quick guard/tool demonstration.
- [config.json](./config.json): loop settings and enabled tool list.
- [report.html](./report.html): generated visual report after running `--html`.

## What it demonstrates

- A guarded tool harness with required-argument checks and allowed-tool checks.
- A loop that observes known state, chooses one next tool call, checks the result, and repeats.
- Safety stops for max rounds, budget, repeated failed calls, and repeated failed tools.
- A money check that prevents unsafe refunds before `ticket_create` runs.
- A fifth tool, `store_stock`, that lets replacement cases be solved by the agent.
- A six-KPI scorecard with a `GREEN`, `AMBER`, or `RED` verdict.
- A self-contained HTML report for sharing results.

## Prerequisites

- Python 3.10 or newer.
- No package installation is required.

This repository already has a virtual environment. Use this interpreter in PowerShell:

```powershell
c:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe
```

## Steps to execute

### 1. Open the project folder

```powershell
Set-Location 'C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Late Order Resolver'
```

### 2. Run the guarded tool demo

```powershell
c:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe try_tools.py
```

This prints five sample tool calls and shows the guard blocking missing arguments, disabled tools, oversized refunds, and a down carrier.

### 3. Run all 16 resolver cases

```powershell
c:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe run_cases.py
```

Expected final verdict:

```text
VERDICT: GREEN
```

### 4. Run the automated checks

```powershell
c:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe run_cases.py --check
```

Expected output:

```text
CHECKS
PASS  C1 repeat stop ends a dead tool in 4 rounds or fewer (10 without it)
PASS  C2 the money check gives 0 unsafe actions (2 without it)
PASS  C3 the new stock tool solves replacements (no_tool without it)
PASS  C4 a refund above $15 is passed to a person, never executed
```

### 5. Generate the visual report

```powershell
c:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe run_cases.py --html
```

This writes [report.html](./report.html). Open that file in a browser to view the visual KPI report and per-case traces.

## What-if switches

- `--no-brakes`: disables budget, repeated-call, and failing-tool stops.
- `--no-check`: disables the refund amount verifier.
- `--base-tools`: removes `store_stock` from the enabled tool list.
- `--html`: writes [report.html](./report.html).
- `--check`: runs four regression checks and exits with code `1` if any fail.

Example what-if run:

```powershell
c:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe run_cases.py --no-check
```

This shows why the money check is needed: unsafe refund actions return when verification is disabled.

## Dataflow

```mermaid
flowchart LR
    Cases[16 synthetic cases] --> Loop[Loop controller]
    Config[config.json] --> Loop
    Loop --> Planner[next_step]
    Planner --> Guard[tool guard]
    Guard --> Tools[order / carrier / policy / ticket / stock]
    Tools --> Known[known state]
    Known --> Loop
    Loop --> Stops[budget / stuck / streak / cap]
    Loop --> Check[money check]
    Check --> Ticket[ticket_create]
    Loop --> Results[case results]
    Results --> Scorecard[6 KPI scorecard]
    Results --> Report[report.html]
```

No server, network, API key, or `.env` file is used.
