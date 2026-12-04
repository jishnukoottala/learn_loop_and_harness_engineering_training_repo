---
tags: [runbook, local-dev]
---

# Local Development Runbook

## Start server

```powershell
Set-Location 'C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Simple-LangGraph'
C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

## Open UI

```text
http://127.0.0.1:8000
```

## Health check

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/health -Method Get
```

## Run tests

```powershell
Set-Location 'C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\Simple-LangGraph'
C:\Users\aiuser69\Documents\Harness_and_Loop_Engineering\.venv\Scripts\python.exe -m pytest -q
```

