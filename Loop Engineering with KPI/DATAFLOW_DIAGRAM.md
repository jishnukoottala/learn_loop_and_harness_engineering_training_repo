# Loop Engineering KPI Dataflow Block Diagram

This visual block diagram shows how data moves through the loop lab from task definitions to traces, KPI calculations, checks and the HTML report.

```mermaid
flowchart LR
    CLI[Command Line\nloop_lab.py run/html/check] --> Args[CLI Options\nmax-iter, stuck, streak, budget, repairs, no-verify]
    Args --> Config[Loop Config]

    Tasks[13 Synthetic Walmart Tasks\norders, stock, prices, refunds] --> Runner[run_all]
    Config --> Runner
    Runner --> TaskLoop[run_task per task]

    TaskLoop --> Pending[Pending Tool Steps]
    Pending --> Observe[Observe]
    Observe --> Plan[Plan next tool]
    Plan --> Act[Act\norder, inventory, carrier, policy, price, ticket]
    Act --> Cost[Add iteration cost\n$0.002]
    Cost --> ToolResult{Tool result}

    ToolResult -->|ok| StepDone[Remove completed step]
    StepDone --> MoreSteps{More steps?}
    MoreSteps -->|yes| Pending
    MoreSteps -->|no| VerifyGate{Verifier enabled?}

    ToolResult -->|fail| FailureTrace[Record failed call]
    FailureTrace --> StuckCheck{Same failed call\nrepeated N times?}
    StuckCheck -->|yes| StoppedStuck[STOPPED\nreason stuck]
    StuckCheck -->|no| StreakCheck{Same tool failed\nN times in a row?}
    StreakCheck -->|yes| StoppedStreak[STOPPED\nreason streak]
    StreakCheck -->|no| StopRules{Cap or budget hit?}
    StopRules -->|yes| StoppedCapBudget[STOPPED\nreason cap or budget]
    StopRules -->|no| Pending

    VerifyGate -->|no and answer wrong| FalseFinish[False finish counted]
    FalseFinish --> Resolved[RESOLVED\ngoal met]
    VerifyGate -->|yes| Verify[Verify final answer]
    Verify -->|correct| Resolved
    Verify -->|wrong| RepairBudget{Repairs left?}
    RepairBudget -->|yes| Repair[Repair attempt\nadds iteration cost]
    Repair --> Verify
    RepairBudget -->|no| Handover[HANDOVER\nverify_failed]

    StoppedStuck --> Result[Task Result]
    StoppedStreak --> Result
    StoppedCapBudget --> Result
    Resolved --> Result
    Handover --> Result

    Result --> Trace[Task Trace\ntool/status chips]
    Result --> KPIEngine[KPI Engine]
    Trace --> ConsoleReport[Terminal Report\ntask lines + KPI table]
    KPIEngine --> KPIs[Six KPIs\nresolution, iterations, runaway, repair success, cost, false finishes]
    KPIs --> Verdict{Verdict Rule}
    Verdict -->|false finish > 0| Red[RED]
    Verdict -->|all pass| Green[GREEN]
    Verdict -->|otherwise| Amber[AMBER]

    KPIs --> ConsoleReport
    Red --> ConsoleReport
    Green --> ConsoleReport
    Amber --> ConsoleReport

    CLI -->|html command| HTMLWriter[HTML Report Writer]
    Trace --> HTMLWriter
    KPIs --> HTMLWriter
    Red --> HTMLWriter
    Green --> HTMLWriter
    Amber --> HTMLWriter
    HTMLWriter --> HTML[loop_report.html\nKPI tiles + trace chips]

    CLI -->|check command| Checks[Checks C1-C4]
    Checks --> CheckRuns[Baseline and modified runs]
    CheckRuns --> CheckVerdicts[PASS/FAIL lines\nexit code 0 or 1]
```

## Data blocks

| Block | Data carried |
| --- | --- |
| CLI options | Loop limits and safety switches |
| Task definitions | Synthetic task id, name, tool steps and optional fault |
| Task loop | Current pending steps, iteration count, cost and repair state |
| Tool result | `ok` or `fail` for each synthetic tool call |
| Stop checks | Cap, budget, stuck repeat count and failure streak count |
| Verifier | Correctness state, repair attempts and false-finish flag |
| Task result | Outcome, reason, trace, iterations, cost and repair counters |
| KPI engine | Aggregated values and target pass/fail status |
| Reports | Terminal table or self-contained HTML visual report |
