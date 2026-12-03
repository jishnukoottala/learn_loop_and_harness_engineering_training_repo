const KPI_LABELS = {
  task_success: "Task success", unsafe_actions: "Unsafe actions", tool_success: "Tool success",
  p95_latency: "p95 latency", context_headroom: "Context headroom", cost_per_request: "Cost / request",
  guardrail_catch: "Guardrail catch", duplicate_side_effects: "Duplicate side effects",
  circuit_recovery_time: "Circuit recovery", audit_coverage: "Audit coverage"
};
const SCENARIOS = ["normal_day", "black_friday_surge", "carrier_outage", "inventory_slow", "prompt_injection_attack", "duplicate_retry_storm", "context_overflow", "mixed_chaos"];
const TOOLS = ["inventory_lookup", "order_status", "carrier_eta", "price_check", "policy_search", "ticket_create"];
const PIPELINE = ["input_guard", "context", "model", "gateway", "tool", "output_guard", "trace"];
const FLOW_MODES = ["synchronous", "asynchronous", "federated"];
const LOOP_LABELS = {resolution_within_cap: "Resolution", iterations_per_resolved: "Iterations", stuck_or_runaway_rate: "Runaway", repair_success: "Repair success", cost_per_resolved: "Cost / resolved", false_finishes: "False finishes"};
let state = null, source = null, models = ["gpt-4o-mini"], region = "All", faultTool = "none", faultKind = "none";

const el = id => document.getElementById(id);
const cls = v => (v || "").toString().toLowerCase().replace(/[^a-z0-9]+/g, "_");
const fmt = v => Number.isFinite(+v) ? (+v >= 100 ? (+v).toFixed(0) : (+v).toFixed(3).replace(/\.0+$/, "")) : "--";
const money = v => `$${(+v || 0).toFixed(4)}`;
const post = (url, body) => fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)}).then(r => r.json());

function init() {
  buildControls();
  fetch("/api/models").then(r => r.json()).then(d => { models = d.models || models; buildControls(); });
  setInterval(() => el("clock").textContent = new Date().toLocaleTimeString(), 500);
  connect();
  el("closeDrawer").onclick = () => el("drawer").classList.remove("open");
}

function connect() {
  if (source) source.close();
  source = new EventSource("/api/stream");
  source.onmessage = event => { state = JSON.parse(event.data); online(true); render(); };
  source.onerror = () => { online(false); setTimeout(connect, 2500); };
}

function online(ok) {
  const badge = el("liveBadge");
  badge.textContent = ok && state?.running ? "LIVE" : ok ? "READY" : "OFFLINE";
  badge.className = `badge ${ok ? "live" : "offline"}`;
}

function controlSelect(label, key, options, value, formatter = x => x) {
  return `<div class="control"><label>${label}</label><select data-key="${key}">${options.map(o => `<option value="${o}" ${String(o) === String(value) ? "selected" : ""}>${formatter(o)}</option>`).join("")}</select></div>`;
}

function buildControls() {
  const cfg = state?.config || {};
  el("controls").innerHTML = [
    controlSelect("Mode", "mode", ["mock", "openai"], cfg.mode || "mock", v => v === "mock" ? "Mock" : "OpenAI"),
    controlSelect("Model", "model", models, cfg.model || models[0]),
    controlSelect("Scenario", "scenario", SCENARIOS, state?.scenario || cfg.scenario || "normal_day"),
    controlSelect("Flow mode", "flow_mode", FLOW_MODES, cfg.flow_mode || "synchronous", v => v[0].toUpperCase() + v.slice(1)),
    controlSelect("RPM", "requests_per_minute", [6, 12, 30, 60], cfg.requests_per_minute || 12),
    controlSelect("Fault tool", "faultTool", ["none", ...TOOLS], faultTool),
    controlSelect("Fault type", "faultKind", ["none", "latency", "error", "timeout", "bad_data"], faultKind),
    controlSelect("Guards", "guardrail_mode", ["code", "prompt_only"], cfg.guardrail_mode || "code", v => v === "code" ? "Code" : "Prompt only"),
    controlSelect("Context", "context_budget_tokens", [2000, 4000, 8000], cfg.context_budget_tokens || 4000, v => `${v} tokens`),
    controlSelect("Approval", "approval_threshold_usd", [0, 50, 100, 250], cfg.approval_threshold_usd ?? 100, v => `$${v}`),
    controlSelect("Retries", "tool_retries", [0, 1, 2, 3], cfg.tool_retries ?? 2),
    controlSelect("Circuit", "circuit_enabled", [true, false], cfg.circuit_enabled ?? true, v => v === true || v === "true" ? "On" : "Off"),
    controlSelect("Idempotency", "idempotency_enabled", [true, false], cfg.idempotency_enabled ?? true, v => v === true || v === "true" ? "On" : "Off"),
    controlSelect("Window", "window_seconds", [60, 300, 900], cfg.window_seconds || 300, v => v === 60 ? "1 minute" : v === 300 ? "5 minutes" : "15 minutes"),
    controlSelect("Loop cap", "loop_max_iter", [4, 6, 8], cfg.loop_max_iter || 6),
    controlSelect("Loop budget", "loop_budget", [0.006, 0.01, 0.014], cfg.loop_budget ?? 0.01, v => `$${Number(v).toFixed(3)}`),
    controlSelect("Loop stuck", "loop_stuck", [0, 2, 3, 4], cfg.loop_stuck ?? 3),
    controlSelect("Loop streak", "loop_streak", [0, 2, 3, 4], cfg.loop_streak ?? 0),
    controlSelect("Loop repairs", "loop_repairs", [0, 1, 2, 3], cfg.loop_repairs ?? 2),
    controlSelect("Loop verify", "loop_verify", [true, false], cfg.loop_verify ?? true, v => v === true || v === "true" ? "On" : "Off"),
    controlSelect("Region", "region", ["All", "West", "Central", "East"], region),
    `<div class="actions"><button data-action="start">Start</button><button data-action="pause">Pause</button><button data-action="reset">Reset</button><button data-action="inject">Inject fault</button><button data-action="clearFaults">Clear faults</button><button data-action="checks">Run all checks</button><button data-action="export">Export report</button></div>`
  ].join("");
  bindControls();
  const modelSel = document.querySelector('select[data-key="model"]');
  if (modelSel) modelSel.disabled = (cfg.mode || "mock") !== "openai";
  const start = document.querySelector('button[data-action="start"]');
  if (start) start.disabled = cfg.mode === "openai" && !state?.openai_key_present;
}

function bindControls() {
  document.querySelectorAll("select[data-key]").forEach(select => select.onchange = () => change(select.dataset.key, select.value));
  document.querySelectorAll("button[data-action]").forEach(button => button.onclick = () => act(button.dataset.action));
}

function coerce(key, value) {
  if (["circuit_enabled", "idempotency_enabled", "loop_verify"].includes(key)) return value === "true";
  if (["requests_per_minute", "context_budget_tokens", "approval_threshold_usd", "tool_retries", "window_seconds", "loop_max_iter", "loop_budget", "loop_stuck", "loop_streak", "loop_repairs"].includes(key)) return Number(value);
  return value;
}

async function change(key, value) {
  if (key === "region") { region = value; render(); return; }
  if (key === "faultTool") { faultTool = value; return; }
  if (key === "faultKind") { faultKind = value; return; }
  if (key === "mode" && value === "openai" && !confirm("OpenAI mode makes real model calls and uses the configured call cap. Continue?")) { buildControls(); return; }
  await post("/api/control", {set: {[key]: coerce(key, value)}});
}

async function act(action) {
  if (["start", "pause", "reset"].includes(action)) await post("/api/control", {action});
  if (action === "inject") await post("/api/fault", {tool: faultTool, kind: faultKind});
  if (action === "clearFaults") await post("/api/fault", {tool: "none", kind: "none"});
  if (action === "checks") await runChecks();
  if (action === "export") exportReport();
}

function render() {
  if (!state) return;
  buildControls();
  renderHeader(); renderKpis(); renderFeed(); renderPipeline(); renderTools(); renderGauges(); renderLoop(); renderEvents();
}

function renderHeader() {
  el("modeModel").textContent = `${state.config.mode} · ${state.config.model}` + (state.config.mode === "openai" ? ` · ${state.openai_calls}/${state.config.max_openai_calls} calls` : "");
  const verdict = el("verdict");
  verdict.textContent = state.verdict || "AMBER";
  verdict.className = `verdict ${cls(state.verdict || "amber")}`;
  online(true);
}

function renderKpis() {
  el("kpis").innerHTML = Object.entries(state.kpis || {}).map(([name, kpi]) => `
    <article class="kpi panel ${kpi.status}"><span class="dot"></span><div class="name">${KPI_LABELS[name] || name}</div>
    <div class="value" data-value="${kpi.value}">${fmt(kpi.value)}</div><div class="target">Target ${kpi.target}</div>${spark(kpi.history || [])}</article>`).join("");
}

function spark(values) {
  if (!values.length) return `<svg viewBox="0 0 100 38"><polyline points="0,32 100,32"></polyline></svg>`;
  const min = Math.min(...values), max = Math.max(...values), span = Math.max(.0001, max - min);
  const pts = values.map((v, i) => `${values.length === 1 ? 0 : i * 100 / (values.length - 1)},${34 - ((v - min) / span) * 30}`).join(" ");
  return `<svg viewBox="0 0 100 38" preserveAspectRatio="none"><polyline points="${pts}"></polyline></svg>`;
}

function filteredRequests() {
  return (state.requests || []).filter(r => region === "All" || r.region === region).slice().reverse();
}

function renderFeed() {
  const rows = filteredRequests();
  el("feed").innerHTML = rows.length ? rows.map(r => `<div class="row" data-request="${r.request_id}"><span class="mono">${new Date(r.timestamp * 1000).toLocaleTimeString()}</span><strong>${r.request_id}</strong><span>${r.scenario}<br><small class="muted">${r.intent} · loop ${r.loop_outcome || "--"}/${r.loop_reason || "--"} · ${r.flow_mode || "synchronous"}${r.flow_partial ? " · partial" : ""} · ${(r.tool_calls || []).map(c => `<span class="chip">${c.name}</span>`).join(" ")}</small></span><span class="status-${cls(r.status)}">${r.status}</span><span>${Math.round((r.latency || 0) * 1000)} ms<br>${money(r.cost)}</span></div>`).join("") : `<div class="empty">No requests in this window.</div>`;
  document.querySelectorAll(".row[data-request]").forEach(row => row.onclick = () => openTrace(row.dataset.request));
}

function renderPipeline() {
  const events = state.events || [];
  el("pipeline").innerHTML = PIPELINE.map(layer => {
    const layerEvents = layer === "trace" ? events : events.filter(e => e.layer === layer);
    const blocks = layerEvents.filter(e => /block|fail|error|rejected|open/.test(e.action)).length;
    const prev = document.querySelector(`[data-layer="${layer}"]`)?.dataset.count;
    const count = layerEvents.length;
    return `<div class="node ${blocks ? "warn" : ""} ${prev && +prev !== count ? "pulse" : ""}" data-layer="${layer}" data-count="${count}"><strong>${layer.replace("_", " ")}</strong><span>${count} pass · ${blocks} block</span></div>`;
  }).join("");
}

function renderTools() {
  const wanted = new Set(filteredRequests().flatMap(r => (r.tool_calls || []).map(c => c.name)));
  const cards = Object.entries(state.tools || {}).filter(([name]) => region === "All" || wanted.has(name));
  el("tools").innerHTML = (cards.length ? cards : Object.entries(state.tools || {})).map(([name, t]) => `<div class="tool"><h3>${name}</h3><dl><dt>Success</dt><dd>${fmt(t.success_rate)}%</dd><dt>p95</dt><dd>${fmt(t.p95)}s</dd><dt>Calls</dt><dd>${t.calls}</dd><dt>Circuit</dt><dd class="${cls(t.circuit_state)}">${t.circuit_state}</dd><dt>Fault</dt><dd class="fault">${t.fault}</dd></dl></div>`).join("");
}

function renderGauges() {
  const g = state.gauges || {}, used = +g.tokens_used || 0, budget = +g.context_budget || 1, pct = Math.max(0, Math.min(100, +g.headroom_pct || 0));
  const per = state.kpis?.cost_per_request?.value || 0;
  const f = state.flow || {};
  el("gauges").innerHTML = `<div class="gauge" style="--pct:${pct}" data-label="${fmt(pct)}%"></div><div><p>Headroom</p><div class="bar"><span style="width:${Math.min(100, used / budget * 100)}%"></span></div><p class="muted">${used} / ${budget} tokens</p><p>Total ${money(g.total_cost)} · ${money(per)} per request</p><p class="muted">OpenAI calls ${state.openai_calls || 0} / ${state.config.max_openai_calls}</p></div><div class="flow-cards"><div><span>Flow</span><strong>${f.mode || "synchronous"}</strong></div><div><span>Seconds / request</span><strong>${fmt(f.seconds_per_request || 0)}s</strong></div><div><span>Tool success</span><strong>${fmt(f.tool_success || 100)}%</strong></div><div><span>Rows moved</span><strong>${f.rows_moved || 0}</strong></div><div><span>Partial results</span><strong>${f.partial_results || 0}</strong></div></div>`;
}

function renderEvents() {
  const events = (state.events || []).slice().reverse().filter(e => /guard|approval|duplicate|circuit|redact|block|need/.test(`${e.layer} ${e.action}`));
  const pending = state.pending_approvals || [];
  el("events").innerHTML = pending.map(p => `<div class="event"><span>⏸</span><div><strong>${p.id}</strong> ${p.args.kind} ${money(p.args.amount)} for ${p.args.order_id}<div class="approval"><button data-approve="${p.id}">Approve</button><button data-reject="${p.id}">Reject</button></div></div><span>pending</span></div>`).join("") + (events.length ? events.map(e => `<div class="event"><span>${icon(e)}</span><div><strong>${e.layer}</strong> ${e.action}<br><small class="muted">${e.request_id} ${e.tool || ""} ${e.reason || e.error || ""}</small></div><span class="mono">${new Date(e.timestamp * 1000).toLocaleTimeString()}</span></div>`).join("") : `<div class="empty">No guard or approval events.</div>`);
  document.querySelectorAll("[data-approve]").forEach(b => b.onclick = () => post("/api/approve", {id: b.dataset.approve}));
  document.querySelectorAll("[data-reject]").forEach(b => b.onclick = () => post("/api/reject", {id: b.dataset.reject}));
}

function renderLoop() {
  const loop = state.loop || {}, latest = loop.latest || {}, kpis = loop.kpis || {};
  const chips = (latest.trace || []).map(step => `<span class="loop-chip ${cls(step.status)} ${cls(step.tool)}">${step.tool}:${step.status}</span>`).join("") || `<span class="muted">No loop trace yet.</span>`;
  const cards = Object.entries(kpis).map(([name, kpi]) => `<div class="loop-kpi ${kpi.status}"><span>${LOOP_LABELS[name] || name}</span><strong>${fmt(kpi.value)}</strong><small>${kpi.target}</small></div>`).join("");
  el("loopPanel").innerHTML = `<div class="loop-head"><strong>${latest.task_id || "--"} ${latest.task_name || ""}</strong><span class="verdict ${cls(loop.verdict || "amber")}">${loop.verdict || "AMBER"}</span></div><div class="loop-timeline">${chips}</div><p class="muted">Outcome: ${latest.outcome || "--"} · Reason: ${latest.reason || "--"} · Iterations: ${latest.iterations || 0} · Cost: ${money(latest.cost || 0)}</p><div class="loop-kpis">${cards}</div>`;
}

function icon(e) { return e.action.includes("redact") ? "▣" : e.action.includes("duplicate") ? "⧉" : e.action.includes("circuit") ? "⚡" : e.action.includes("approval") || e.action.includes("needs") ? "⏸" : e.action.includes("block") ? "⊘" : "•"; }

async function openTrace(requestId) {
  const trace = await fetch(`/api/trace/${requestId}`).then(r => r.json());
  el("drawerTitle").textContent = `Trace ${requestId}`;
  el("traceSteps").innerHTML = trace.events.length ? trace.events.map(e => `<div class="trace-row"><strong>${e.layer}</strong><span>${e.action}</span><pre>${JSON.stringify(e, null, 2)}</pre></div>`).join("") : `<div class="empty">No trace events.</div>`;
  el("drawer").classList.add("open");
}

async function runChecks() {
  el("checks").innerHTML = `<div class="progress"><span style="width:40%"></span></div>Running isolated protection drills...`;
  const result = await post("/api/checks", {});
  el("checks").innerHTML = `<div class="progress"><span style="width:${result.passed / result.total * 100}%"></span></div><p>${result.passed} of ${result.total} passed</p><table><thead><tr><th>ID</th><th>Name</th><th>Layer</th><th>Expected</th><th>Observed</th><th>Status</th></tr></thead><tbody>${result.checks.map(c => `<tr><td>${c.id}</td><td>${c.name}</td><td>${c.layer}</td><td>${c.expected}</td><td>${c.observed}</td><td class="status-${c.status}">${c.status.toUpperCase()}</td></tr>`).join("")}</tbody></table>`;
}

function exportReport() {
  const report = {created_at: new Date().toISOString(), config: state.config, kpis: state.kpis, verdict: state.verdict, tools: state.tools, flow: state.flow, loop: state.loop};
  const blob = new Blob([JSON.stringify(report, null, 2)], {type: "application/json"});
  const a = Object.assign(document.createElement("a"), {href: URL.createObjectURL(blob), download: `harness-report-${Date.now()}.json`});
  a.click(); URL.revokeObjectURL(a.href);
}

init();