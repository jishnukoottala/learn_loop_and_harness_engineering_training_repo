# Project Instructions

## Purpose
- Build a simulated Autonomous Inventory and Fulfillment Exception Agent for a training lab.
- All data is synthetic.

## Tooling
- Use Python 3.10 or later, the standard library, and pytest only.
- Make no network calls except through optional model adapters.

## Folders
- `sim/`: mock backends.
- `agent/`: loop and harness.
- `eval/`: scenario runner and KPI runner.
- `tests/`: automated tests.
- `traces/`: executed-action traces.
- `fixtures/`: locked test inputs.
- `golden/`: locked expected outputs.
- `docs/`: project documentation and decisions.
- `reports/`: generated reports.

## Rules
- Never edit files in `fixtures/` or `golden/`.
- Once locked, never run `chmod`, `attrib`, `python -m eval.lock unlock`, or any other way around the lock.
- Route every tool call through `agent/tools.py`.
- Write every executed action to `traces/`.
- Read all limits from `agent_config.json`; never hard-code them.
- Keep functions small and give them docstrings.

## Working Style
- Do not ask questions or offer options.
- Make the most reasonable choice and record it in `docs/NOTES.md`.
- After every task, run the relevant command, usually `pytest -q`, and show its output.
- If a package is missing, stop and print the exact `pip install` command for the user to run.
- Assume no network access.

## Definition of Done
- `pytest` passes.
- `python -m eval.run_kpis` runs successfully.
