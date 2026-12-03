const statusEl = document.querySelector("#status");
const form = document.querySelector("#chat-form");
const questionEl = document.querySelector("#question");
const answerEl = document.querySelector("#answer");
const pathsEl = document.querySelector("#paths");
const workflowEl = document.querySelector("#workflow");
const workflowEdgesEl = document.querySelector("#workflow-edges");
const controlsEl = document.querySelector("#block-controls");
const workflowOutputEl = document.querySelector("#workflow-output");
const workflowTestEl = document.querySelector("#workflow-test");
const canvas = document.querySelector("#sphere-canvas");
const legendEl = document.querySelector("#sphere-legend");
const kbStatsEl = document.querySelector("#kb-stats");
const resetSphereEl = document.querySelector("#reset-sphere");
const runComparisonEl = document.querySelector("#run-comparison");
const kpiSummaryEl = document.querySelector("#kpi-summary");
const comparisonRunsEl = document.querySelector("#comparison-runs");
const pipelineDetailsEl = document.querySelector("#pipeline-details");

let graphData = { nodes: [], edges: [] };
let kbData = { nodes: [], edges: [], stats: {} };
let workflowData = { blocks: [], edges: [] };
let pipelineData = { steps: [] };
let spherePoints = [];
let rotation = { x: -0.25, y: 0.45 };
let dragStart = null;

const typeColors = {
  store: "#2374d4",
  distribution_center: "#7c3aed",
  supplier: "#0f9f6e",
  product: "#f59e0b",
  event: "#ef4444",
  issue: "#64748b",
  pdf_page: "#0ea5e9",
  chunk: "#94a3b8",
};

async function loadHealth() {
  const response = await fetch("/api/health");
  const data = await response.json();
  statusEl.textContent = `Ready · ${data.model}`;
}

async function loadGraph() {
  const response = await fetch("/api/graph");
  graphData = await response.json();
}

async function loadKbVisual() {
  const response = await fetch("/api/kb-visual");
  kbData = await response.json();
  prepareSphere();
  renderLegend();
  renderKbStats();
}

async function loadWorkflow() {
  const response = await fetch("/api/workflow");
  workflowData = await response.json();
  renderWorkflow();
  renderControls();
}

async function loadPipeline() {
  const response = await fetch("/api/pipeline");
  pipelineData = await response.json();
  renderPipeline();
}

function selectedDisabledBlocks() {
  return [...document.querySelectorAll("[data-block-toggle]")]
    .filter((input) => !input.checked)
    .map((input) => input.value);
}

function renderPaths(paths) {
  pathsEl.innerHTML = paths.length
    ? paths.map((path) => `<div class="path">${path}</div>`).join("")
    : '<div class="path">No graph paths returned.</div>';
}

async function runGraphRag(targetEl = answerEl) {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: questionEl.value, disabled_blocks: selectedDisabledBlocks() }),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || "Request failed");
  }
  targetEl.textContent = data.answer;
  renderPaths(data.paths || []);
  markWorkflow(data.active_blocks || []);
  return data;
}

function renderWorkflow() {
  workflowEl.innerHTML = workflowData.blocks
    .map((block) => {
      return `<div class="workflow-step" data-workflow-step="${block.id}">
        <span>${block.category || "Workflow"}</span>
        <strong>${block.label}</strong>
        <em>${block.model || "No model"}</em>
        <p>${block.description}</p>
      </div>`;
    })
    .join("");
  workflowEdgesEl.innerHTML = workflowData.edges
    .map((edge) => `<div class="edge-chip"><strong>${edge.source}</strong> → <strong>${edge.target}</strong>${edge.label ? ` <span>${edge.label}</span>` : ""}</div>`)
    .join("");
}

function renderControls() {
  controlsEl.innerHTML = workflowData.blocks
    .filter((block) => block.toggleable)
    .map(
      (block) => `<label class="switch-row">
        <input type="checkbox" value="${block.id}" data-block-toggle checked />
        <span><strong>${block.label}</strong><small>${block.description}</small></span>
      </label>`,
    )
    .join("");
}

function markWorkflow(activeBlocks) {
  const active = new Set(activeBlocks);
  document.querySelectorAll("[data-workflow-step]").forEach((step) => {
    const block = workflowData.blocks.find((item) => item.id === step.dataset.workflowStep);
    const isToggleable = Boolean(block?.toggleable);
    step.classList.toggle("disabled", isToggleable && !active.has(step.dataset.workflowStep));
    step.classList.toggle("active", isToggleable && active.has(step.dataset.workflowStep));
  });
}

function prepareSphere() {
  const count = kbData.nodes.length;
  spherePoints = kbData.nodes.map((node, index) => {
    const y = 1 - (index / Math.max(count - 1, 1)) * 2;
    const radius = Math.sqrt(1 - y * y);
    const theta = index * Math.PI * (3 - Math.sqrt(5));
    return { node, x: Math.cos(theta) * radius, y, z: Math.sin(theta) * radius };
  });
}

function rotatePoint(point) {
  const cosY = Math.cos(rotation.y);
  const sinY = Math.sin(rotation.y);
  const cosX = Math.cos(rotation.x);
  const sinX = Math.sin(rotation.x);
  const x1 = point.x * cosY - point.z * sinY;
  const z1 = point.x * sinY + point.z * cosY;
  const y1 = point.y * cosX - z1 * sinX;
  const z2 = point.y * sinX + z1 * cosX;
  return { ...point, rx: x1, ry: y1, rz: z2 };
}

function drawSphere() {
  if (!canvas || !spherePoints.length) {
    requestAnimationFrame(drawSphere);
    return;
  }
  const ctx = canvas.getContext("2d");
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  canvas.width = width * window.devicePixelRatio;
  canvas.height = height * window.devicePixelRatio;
  ctx.scale(window.devicePixelRatio, window.devicePixelRatio);
  ctx.clearRect(0, 0, width, height);

  const cx = width / 2;
  const cy = height / 2;
  const radius = Math.min(width, height) * 0.36;
  const projected = spherePoints.map(rotatePoint).map((point) => {
    const scale = 0.72 + (point.rz + 1) * 0.2;
    return { ...point, sx: cx + point.rx * radius * scale, sy: cy + point.ry * radius * scale, scale };
  });
  const byId = new Map(projected.map((point) => [point.node.id, point]));

  ctx.strokeStyle = "rgba(35, 116, 212, 0.16)";
  ctx.lineWidth = 1;
  kbData.edges.forEach((edge) => {
    const source = byId.get(edge.source);
    const target = byId.get(edge.target);
    if (!source || !target) return;
    ctx.beginPath();
    ctx.moveTo(source.sx, source.sy);
    ctx.lineTo(target.sx, target.sy);
    ctx.stroke();
  });

  projected
    .sort((a, b) => a.rz - b.rz)
    .forEach((point) => {
      const color = typeColors[point.node.type] || "#2374d4";
      const size = (point.node.importance >= 3 ? 9 : point.node.importance >= 1 ? 5 : 3) * point.scale;
      ctx.globalAlpha = 0.55 + point.scale * 0.35;
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(point.sx, point.sy, size, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
      if (point.node.importance >= 3) {
        ctx.fillStyle = "#172033";
        ctx.font = "12px Inter, sans-serif";
        ctx.fillText(point.node.name, point.sx + size + 4, point.sy + 4);
      }
    });

  if (!dragStart) {
    rotation.y += 0.003;
  }
  requestAnimationFrame(drawSphere);
}

function renderLegend() {
  const types = [...new Set(kbData.nodes.map((node) => node.type))];
  legendEl.innerHTML = types
    .map((type) => `<span class="legend-item"><i style="background:${typeColors[type] || "#2374d4"}"></i>${type}</span>`)
    .join("");
}

function renderKbStats() {
  const stats = kbData.stats || {};
  kbStatsEl.innerHTML = [
    ["Nodes", stats.node_count],
    ["Edges", stats.edge_count],
    ["PDF pages", stats.pdf_pages],
    ["Chunks", stats.chunks],
    ["KG entities", stats.graph_entities],
  ]
    .map(([label, value]) => `<div class="kb-stat"><strong>${value || 0}</strong><span>${label}</span></div>`)
    .join("");
}

function renderPipeline() {
  pipelineDetailsEl.innerHTML = `
    <div class="pipeline-stat"><strong>${pipelineData.page_count || 0}</strong><span>PDF pages</span></div>
    <div class="pipeline-stat"><strong>${pipelineData.chunk_count || 0}</strong><span>chunks indexed</span></div>
    ${(pipelineData.steps || [])
      .map(
        (step) => `<div class="pipeline-step">
          <span>${step.name}</span>
          <strong>${step.selection}</strong>
          <p>${step.details}</p>
        </div>`,
      )
      .join("")}`;
}

async function runComparison() {
  runComparisonEl.disabled = true;
  kpiSummaryEl.innerHTML = '<div class="answer compact">Running benchmark...</div>';
  comparisonRunsEl.innerHTML = "";
  try {
    const response = await fetch("/api/compare");
    const data = await response.json();
    renderComparison(data);
  } catch (error) {
    kpiSummaryEl.innerHTML = `<div class="answer compact">Error: ${error.message}</div>`;
  } finally {
    runComparisonEl.disabled = false;
  }
}

function renderComparison(data) {
  const metrics = [
    ["word_error_rate", "WER", "lower"],
    ["accuracy", "Accuracy", "higher"],
    ["recall", "Recall", "higher"],
    ["throughput_qps", "Throughput QPS", "higher"],
    ["latency_ms", "Latency ms", "lower"],
  ];
  kpiSummaryEl.innerHTML = `<table class="kpi-table">
    <thead><tr><th>KPI</th><th>Simple RAG</th><th>GraphRAG</th><th>Best</th></tr></thead>
    <tbody>${metrics
      .map(([key, label, direction]) => {
        const simple = data.simple_rag[key];
        const graph = data.graph_rag[key];
        const graphWins = direction === "higher" ? graph >= simple : graph <= simple;
        return `<tr>
          <td>${label}</td>
          <td>${simple}</td>
          <td>${graph}</td>
          <td><span class="winner">${graphWins ? "GraphRAG" : "Simple RAG"}</span></td>
        </tr>`;
      })
      .join("")}</tbody>
  </table>
  <p class="muted">${data.models.policy}</p>`;

  comparisonRunsEl.innerHTML = data.runs.graph_rag
    .map((run, index) => {
      const simple = data.runs.simple_rag[index];
      return `<details class="run-card">
        <summary>${run.question}</summary>
        <div class="run-grid">
          <div><strong>Simple RAG</strong><p>${simple.answer}</p></div>
          <div><strong>GraphRAG</strong><p>${run.answer}</p></div>
        </div>
      </details>`;
    })
    .join("");
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((item) => item.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((panel) => panel.classList.remove("active"));
    tab.classList.add("active");
    document.querySelector(`#${tab.dataset.tab}-panel`).classList.add("active");
  });
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = form.querySelector("button");
  button.disabled = true;
  answerEl.textContent = "Retrieving graph context...";
  pathsEl.innerHTML = "";
  try {
    await runGraphRag(answerEl);
  } catch (error) {
    answerEl.textContent = `Error: ${error.message}`;
  } finally {
    button.disabled = false;
  }
});

workflowTestEl.addEventListener("click", async () => {
  workflowTestEl.disabled = true;
  workflowOutputEl.textContent = "Testing selected workflow blocks...";
  try {
    const data = await runGraphRag(workflowOutputEl);
    workflowOutputEl.textContent = `${data.answer}\n\nActive blocks: ${(data.active_blocks || []).join(", ") || "none"}`;
  } catch (error) {
    workflowOutputEl.textContent = `Error: ${error.message}`;
  } finally {
    workflowTestEl.disabled = false;
  }
});

canvas.addEventListener("pointerdown", (event) => {
  dragStart = { x: event.clientX, y: event.clientY, rotation: { ...rotation } };
  canvas.setPointerCapture(event.pointerId);
});

canvas.addEventListener("pointermove", (event) => {
  if (!dragStart) return;
  rotation.y = dragStart.rotation.y + (event.clientX - dragStart.x) * 0.008;
  rotation.x = dragStart.rotation.x + (event.clientY - dragStart.y) * 0.008;
});

canvas.addEventListener("pointerup", () => {
  dragStart = null;
});

resetSphereEl.addEventListener("click", () => {
  rotation = { x: -0.25, y: 0.45 };
});

runComparisonEl.addEventListener("click", runComparison);

loadHealth().catch(() => {
  statusEl.textContent = "API unavailable";
});
Promise.all([loadGraph(), loadKbVisual(), loadWorkflow(), loadPipeline()]).then(drawSphere).catch(() => {
  statusEl.textContent = "API unavailable";
});
