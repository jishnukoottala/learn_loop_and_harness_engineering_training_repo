"use strict";

const fs = require("fs");
const path = require("path");
const { TARGETS, predict } = require("./model");

function convert(value) {
  if (value === "true") return true;
  if (value === "false") return false;
  if (value.trim() !== "" && Number.isFinite(Number(value))) return Number(value);
  return value;
}

function applyOverrides(config, entries) {
  const result = { ...config };
  for (const entry of entries) {
    const separator = entry.indexOf("=");
    if (separator < 1) {
      throw new Error(`Invalid override '${entry}'; expected key=value`);
    }
    const key = entry.slice(0, separator);
    if (!(key in result)) {
      throw new Error(`Unknown configuration key '${key}'`);
    }
    result[key] = convert(entry.slice(separator + 1));
  }
  return result;
}

function passes(value, target) {
  if (target.operator === ">=") return value >= target.value;
  if (target.operator === "<=") return value <= target.value;
  return value === target.value;
}

function formatValue(key, value) {
  if (["auto", "correct", "unsafe", "esc", "audit"].includes(key)) {
    return `${(value * 100).toFixed(1)}%`;
  }
  if (key === "cost") return `$${value.toFixed(3)}`;
  if (key === "lat") return `${value.toFixed(1)}s`;
  if (key === "iters") return value.toFixed(2);
  return String(value);
}

function formatTarget(key, target) {
  return `${target.operator} ${formatValue(key, target.value)}`;
}

const root = path.resolve(__dirname, "..");
const stored = JSON.parse(fs.readFileSync(path.join(root, "agent_config.json"), "utf8"));
const config = applyOverrides(stored, process.argv.slice(2));
const values = predict(config);

console.log(`${"KPI".padEnd(38)}${"Predicted".padEnd(14)}${"Target".padEnd(14)}Result`);
for (const [key, target] of Object.entries(TARGETS)) {
  console.log(
    `${target.name.padEnd(38)}`
      + `${formatValue(key, values[key]).padEnd(14)}`
      + `${formatTarget(key, target).padEnd(14)}`
      + `${passes(values[key], target) ? "PASS" : "FAIL"}`
  );
}
