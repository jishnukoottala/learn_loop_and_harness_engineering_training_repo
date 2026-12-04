---
tags: [runbook, load-testing, k6, jmeter]
---

# Load Test Runbook

## Safety rule

Use `disabled_blocks: ["generation"]` for high-volume tests unless hosted LLM quota and rate limits are explicitly approved.

## k6 full profile

```powershell
Set-Location 'C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Simple-LangGraph'
$env:BASE_URL='http://127.0.0.1:8000'
$env:TOTAL_USERS='50000'
$env:TARGET_RATE='500'
$env:PRE_ALLOCATED_VUS='200'
$env:MAX_VUS='1000'
<path-to-k6> run --summary-export .\load-tests\k6-50000-summary.json .\load-tests\k6-graphrag-load.js
```

## JMeter full profile

```powershell
Set-Location 'C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Simple-LangGraph'
<path-to-jmeter> -n -t .\load-tests\jmeter-graphrag-load.jmx -JTHREADS=200 -JLOOPS=250 -JRESULTS_FILE=.\load-tests\jmeter-50000-results.jtl -l .\load-tests\jmeter-50000-results.jtl
```

## Acceptance gates

- Error rate `< 1%`
- P95 latency `< 1000 ms`
- P99 latency `< 2000 ms`
- Post-load `GET /api/health` returns `status: ok`

