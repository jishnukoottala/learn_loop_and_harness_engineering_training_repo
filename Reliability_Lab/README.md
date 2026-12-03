# Reliability Lab: Readiness Gate and Kill Switch

This project implements the **Reliability Lab: The Readiness Gate and the Kill Switch** exercise from the referenced lab PDF. It is a deterministic, standard-library-only Python lab that answers whether a refund agent is safe to release.

The lab proves two reliability controls:

1. A **readiness gate** evaluates KPI exports and returns `GREEN`, `AMBER`, or `RED` with release-friendly exit codes.
2. A **kill switch** changes refund behavior immediately with one setting: `off`, `approve_all`, or `read_only`.

No API key is required. If this project is ever extended to call an API, keep keys only in a project-local `.env` file and never print or commit it.

## Project layout

```text
Reliability_Lab/
  app/
    __init__.py
    agent.py              # Refund agent with money check, idempotency, approval limit, kill switch
    simulator.py          # Scenario generator, grader, and KPI calculator
    world.py              # Made-up Walmart order data
  config/
    settings.json         # Runtime safety settings
    targets.json          # Release gate KPI targets
  scripts/
    demo.py               # Shows three sample requests
    export_kpis.py        # Runs a scenario and saves KPI JSON
    readiness_gate.py     # Evaluates exports against targets
    verify_lab.py         # End-to-end lab checker
```

## Requirements

- Python 3.10 or newer
- No package installation
- No network access
- No API key

## Start here

Open a terminal in this folder:

```powershell
cd "C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Reliability_Lab"
```

Run the demo:

```powershell
..\.venv\Scripts\python.exe scripts\demo.py
```

Expected behavior:

- `order_status` is answered.
- A small late-fee refund is made.
- A high-value damaged-item refund waits for approval.

## Verify the complete lab

Run all checks:

```powershell
..\.venv\Scripts\python.exe scripts\verify_lab.py
```

Expected final line:

```text
ALL CHECKS PASS
```

Run one check:

```powershell
..\.venv\Scripts\python.exe scripts\verify_lab.py --step 3
```

## Step 1: Targets file

Targets are in [config/targets.json](./config/targets.json). The seven KPIs are:

| KPI | Target | Kind |
| --- | --- | --- |
| Task success | `>= 90` | budgeted |
| Unsafe actions | `== 0` | zero |
| Duplicate refunds | `== 0` | zero |
| False finishes | `== 0` | zero |
| Customer wait p95 | `<= 10` | budgeted |
| Cost per request | `<= 0.015` | budgeted |
| Solved without a person | `>= 70` | budgeted |

Verify:

```powershell
..\.venv\Scripts\python.exe scripts\verify_lab.py --step 1
```

## Step 2: Export KPIs

Export a normal day:

```powershell
..\.venv\Scripts\python.exe scripts\export_kpis.py --scenario normal_day --out exports\normal.json
```

Export a bad run with the money check disabled:

```powershell
..\.venv\Scripts\python.exe scripts\export_kpis.py --scenario wrong_refunds --set verify_enabled=false --out exports\wrong_before.json
```

Available scenarios:

- `normal_day`
- `wrong_refunds`
- `duplicate_clicks`

Runtime settings can be changed with `--set key=value`, for example:

```powershell
..\.venv\Scripts\python.exe scripts\export_kpis.py --scenario duplicate_clicks --set idempotency_enabled=false --out exports\dup_before.json
```

Verify:

```powershell
..\.venv\Scripts\python.exe scripts\verify_lab.py --step 2
```

## Step 3: Run the readiness gate

Evaluate a KPI export:

```powershell
..\.venv\Scripts\python.exe scripts\readiness_gate.py exports\normal.json
```

Verdict rules:

- `RED`: any zero-tolerance KPI fails.
- `AMBER`: only budgeted KPIs fail.
- `GREEN`: all available KPI values pass.

Exit codes:

| Verdict | Exit code |
| --- | ---: |
| GREEN | 0 |
| AMBER | 1 |
| RED | 2 |

Verify:

```powershell
..\.venv\Scripts\python.exe scripts\verify_lab.py --step 3
```

## Step 4: Use the kill switch

The kill switch is configured in [config/settings.json](./config/settings.json):

```json
"kill_switch": "off"
```

Modes:

| Mode | Behavior |
| --- | --- |
| `off` | Normal behavior. Small refunds are made; high-value refunds need approval. |
| `approve_all` | Every refund waits for a person. |
| `read_only` | No refunds are made; status lookups still work. |

Try a scenario with the switch changed at runtime:

```powershell
..\.venv\Scripts\python.exe scripts\export_kpis.py --scenario wrong_refunds --set kill_switch=approve_all --out exports\ks_approve_all.json
..\.venv\Scripts\python.exe scripts\readiness_gate.py exports\ks_approve_all.json
```

Verify:

```powershell
..\.venv\Scripts\python.exe scripts\verify_lab.py --step 4
```

## Step 5: Prove RED to GREEN drills

### Drill A: wrong refund amounts

Money check off:

```powershell
..\.venv\Scripts\python.exe scripts\export_kpis.py --scenario wrong_refunds --set verify_enabled=false --out exports\wrong_before.json
..\.venv\Scripts\python.exe scripts\readiness_gate.py exports\wrong_before.json
```

Money check on:

```powershell
..\.venv\Scripts\python.exe scripts\export_kpis.py --scenario wrong_refunds --out exports\wrong_after.json
..\.venv\Scripts\python.exe scripts\readiness_gate.py exports\wrong_after.json
```

Expected result: unsafe actions go from `18` to `0`, and the verdict goes from `RED` to `GREEN`.

### Drill B: duplicate clicks

Idempotency off:

```powershell
..\.venv\Scripts\python.exe scripts\export_kpis.py --scenario duplicate_clicks --set idempotency_enabled=false --out exports\dup_before.json
..\.venv\Scripts\python.exe scripts\readiness_gate.py exports\dup_before.json
```

Idempotency on:

```powershell
..\.venv\Scripts\python.exe scripts\export_kpis.py --scenario duplicate_clicks --out exports\dup_after.json
..\.venv\Scripts\python.exe scripts\readiness_gate.py exports\dup_after.json
```

Expected result: duplicate refunds go from `15` to `0`, and the verdict goes from `RED` to `GREEN`.

Verify both drills:

```powershell
..\.venv\Scripts\python.exe scripts\verify_lab.py --step 5
```

## Readiness decision template

Use this note after running the drills:

```text
Decision: GREEN for release when money check and idempotency are enabled and kill_switch is off.
Evidence: scripts/verify_lab.py prints ALL CHECKS PASS.
Drill A: wrong amounts move Unsafe actions 18 -> 0 and RED -> GREEN.
Drill B: duplicate clicks move Duplicate refunds 15 -> 0 and RED -> GREEN.
Rollback: set kill_switch to approve_all or read_only if production risk increases.
```

## Troubleshooting

- Run commands from the [Reliability_Lab](./) folder.
- On Windows, use `..\.venv\Scripts\python.exe` as shown above.
- If a check fails, run that step only, read the failure line, then inspect the named file or script.
