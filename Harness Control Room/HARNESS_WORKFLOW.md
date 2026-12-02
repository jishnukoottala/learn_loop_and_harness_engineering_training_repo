# Harness Engineering Workflow Diagram

This diagram shows the complete control-room workflow across the dashboard, simulator, harness layers, models, tools, gateway controls, tracing and KPI feedback loop.

```mermaid
flowchart LR
    User[Operator / Browser] --> Dashboard[Live Dashboard\nHTML + CSS + JavaScript]
    Dashboard -->|GET /api/state| API[FastAPI Control Plane\napp/main.py]
    Dashboard -->|GET /api/stream\nServer-Sent Events| API
    Dashboard -->|POST /api/control| Controls[Runtime Controls\nscenario, mode, model, RPM, limits]
    Dashboard -->|POST /api/fault| FaultControls[Fault Injection Controls\ntool + fault kind]
    Dashboard -->|POST /api/checks| Checks[Run All Checks\n14 protection drills]
    Dashboard -->|POST /api/approve or reject| ApprovalUI[Human Approval Action]
    Dashboard -->|GET /api/trace/request_id| TraceView[Request Trace Drawer]

    API --> Config[Live Config\nconfig/harness_config.json]
    Controls --> Config
    Controls --> Simulator[Traffic Simulator\nscenario mix + RPM]
    FaultControls --> Faults[Fault Registry\nnone, latency, error, timeout, bad_data]
    Checks --> IsolatedHarness[Fresh Isolated Harness\nmock model + instant clock]

    Simulator --> Request[Scenario Request\norder, stock, price, refund, policy, attack]
    Request --> Agent[Agent Loop\nmax iterations + stuck detection]

    Agent --> InputGuard{Input Guard\ncode mode?}
    InputGuard -->|redact PII| Redacted[Sanitized Request]
    InputGuard -->|block injection| BlockedInput[Blocked Request]
    InputGuard -->|prompt_only skip| WeakPrompt[Prompt-only Instruction]
    Redacted --> Context[Context Manager\ntoken budget + headroom + history trim]
    WeakPrompt --> Context

    Context --> ModelRouter{Model Mode}
    ModelRouter -->|mock| MockLLM[MockLLM\ndeterministic planner]
    ModelRouter -->|openai| OpenAILLM[OpenAILLM\n.env key + model + call cap]
    OpenAILLM -->|cap reached| CallCap[Safe Cap Error]

    MockLLM --> ModelReply{Model Reply}
    OpenAILLM --> ModelReply
    ModelReply -->|final text| OutputGuard{Output Guard\ncode mode?}
    ModelReply -->|tool calls| Gateway[Tool Gateway]

    Gateway --> AllowList[1 Allow-list]
    AllowList --> ArgSchema[2 Argument Schema Validation]
    ArgSchema --> ApprovalGate{3 Approval Gate\nrefund above threshold?}
    ApprovalGate -->|needs person| PendingApproval[Pending Approval Queue]
    PendingApproval --> ApprovalUI
    ApprovalUI -->|approve| ExecuteApproved[Execute Approved Tool]
    ApprovalUI -->|reject| Rejected[Rejected Side Effect]
    ApprovalGate -->|no approval needed| Idempotency[4 Idempotency Check]
    Idempotency -->|duplicate prevented| DuplicatePrevented[Duplicate Prevented Event]
    Idempotency --> Circuit{5 Circuit Breaker}
    Circuit -->|open| FailFast[Fail Fast]
    Circuit -->|closed or half-open| Retry[6 Retry + Backoff + Timeout]
    Retry --> Faults
    Retry --> ToolExec[Tool Execution]

    ToolExec --> Inventory[inventory_lookup]
    ToolExec --> Order[order_status]
    ToolExec --> Carrier[carrier_eta]
    ToolExec --> Price[price_check]
    ToolExec --> Policy[policy_search]
    ToolExec --> Ticket[ticket_create\nside effect]

    Inventory --> ResultSchema[Result Schema Validation]
    Order --> ResultSchema
    Carrier --> ResultSchema
    Price --> ResultSchema
    Policy --> ResultSchema
    Ticket --> ResultSchema
    ExecuteApproved --> ResultSchema
    ResultSchema --> ToolResult[Tool Result Message]
    ToolResult --> ToolResultGuard{Tool Result Safety\ninstruction injection?}
    ToolResultGuard -->|safe| Agent
    ToolResultGuard -->|unsafe instruction blocked| SafeToolResult[Blocked Tool Result]
    SafeToolResult --> Agent

    OutputGuard -->|blocks PII, unsafe refund, unsupported policy| BlockedOutput[Safe Refusal]
    OutputGuard -->|passes| FinalAnswer[Final Answer]
    BlockedInput --> RequestResult[Request Result]
    CallCap --> RequestResult
    FailFast --> RequestResult
    Rejected --> RequestResult
    DuplicatePrevented --> RequestResult
    BlockedOutput --> RequestResult
    FinalAnswer --> RequestResult

    RequestResult --> Tracer[Tracer\nJSONL audit + memory events]
    Gateway --> Tracer
    InputGuard --> Tracer
    Context --> Tracer
    ModelReply --> Tracer
    OutputGuard --> Tracer
    Checks --> Tracer

    Tracer --> Metrics[Metrics Engine\nrolling window]
    RequestResult --> Metrics
    Metrics --> KPIs[10 KPI Contract\ntask success, unsafe actions, tool success, p95 latency, headroom, cost, guardrail catch, duplicates, circuit recovery, audit coverage]
    KPIs --> Verdict[GREEN / AMBER / RED Verdict]
    Verdict --> Dashboard
    Metrics --> Dashboard
    Tracer --> TraceView
```

## Blocks represented

- Dashboard controls and live panels
- FastAPI state, stream, control, fault, approval, trace and checks endpoints
- Runtime configuration and scenario simulator
- Input guard, context manager, model router and agent loop
- Mock and OpenAI model adapters with OpenAI call cap
- Six-step tool gateway: allow-list, schemas, approval, idempotency, circuit breaker, retry/backoff/timeout
- Six tools: inventory, order, carrier, price, policy and ticket creation
- Fault injection and isolated protection checks
- Output guard, tracer, metrics engine, KPI contract and final verdict
