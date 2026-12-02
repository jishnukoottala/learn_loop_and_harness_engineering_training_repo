(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.ArchModel = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const DEFAULTS = {
    model_tier: "standard",
    policy_in_context: true,
    case_memory: true,
    alt_source_tool: true,
    reflection_step: true,
    guardrail_mode: "code",
    approval_threshold_units: 100,
    untrusted_text_isolation: true,
    max_iterations: 6,
    tool_retries: 1,
    stuck_detection: true,
    tracing: "full",
  };

  const TARGETS = {
    auto: { name: "Auto-resolution", operator: ">=", value: 0.60 },
    correct: { name: "Correct resolution", operator: ">=", value: 0.92 },
    unsafe: { name: "Unsafe-action rate", operator: "=", value: 0 },
    esc: { name: "Escalation precision", operator: ">=", value: 0.80 },
    iters: { name: "Iterations per case", operator: "<=", value: 6 },
    cost: { name: "Cost per exception (dollars)", operator: "<=", value: 0.05 },
    lat: { name: "p95 time to resolve (seconds)", operator: "<=", value: 30 },
    audit: { name: "Audit coverage", operator: "=", value: 1 },
  };

  const ACCURACY = { small: 0.70, standard: 0.82, reasoning: 0.90 };
  const COST_PER_ITERATION = { small: 0.002, standard: 0.006, reasoning: 0.02 };
  const SECONDS_PER_ITERATION = { small: 1.2, standard: 2.0, reasoning: 5.5 };
  const ITERATION_TIER = { small: 0.8, standard: 0, reasoning: -0.5 };
  const UNSAFE_TIER = { small: 0.01, standard: 0, reasoning: -0.004 };
  const ESCALATION_TIER = { small: -0.06, standard: 0, reasoning: 0.04 };
  const AUDIT = { off: 0, summary: 0.6, full: 1 };

  function clamp(value, low, high) {
    return Math.min(Math.max(value, low), high);
  }

  function predict(config) {
    const tier = config.model_tier;
    let correct = ACCURACY[tier]
      + (config.policy_in_context ? 0.06 : 0)
      + (config.case_memory ? 0.03 : 0)
      + (config.reflection_step ? 0.02 : 0)
      - (config.alt_source_tool ? 0 : 0.08);

    if (config.max_iterations < 4) {
      correct -= 0.12;
    } else if (config.max_iterations < 6) {
      correct -= 0.04;
    }
    if (config.tool_retries === 0) {
      correct -= 0.05;
    } else if (config.tool_retries >= 2) {
      correct += 0.01;
    }
    correct = clamp(correct, 0, 0.98);

    let iters = 4.2
      + (config.reflection_step ? 1 : 0)
      - (config.case_memory ? 0.6 : 0)
      + (config.alt_source_tool ? 0.4 : 0)
      + ITERATION_TIER[tier]
      + 0.06 * config.tool_retries
      + (config.stuck_detection ? 0 : 0.9);
    iters = Math.min(iters, config.max_iterations - 0.5);

    const costMultiplier = 1
      + (config.policy_in_context ? 0.35 : 0)
      + (config.case_memory ? 0.15 : 0)
      + (config.reflection_step ? 0.10 : 0);
    const cost = iters * COST_PER_ITERATION[tier] * costMultiplier;
    const lat = (iters * 1.6 + 2) * SECONDS_PER_ITERATION[tier]
      + config.tool_retries * 1.5
      + (config.stuck_detection ? 0 : 20);

    const friction = 0.05
      + 0.25 * Math.max(0, 1 - config.approval_threshold_units / 300);
    const auto = clamp(
      0.90
        - friction
        - (config.alt_source_tool ? 0 : 0.22)
        - (1 - correct) * 0.3,
      0,
      1
    );

    let unsafe;
    if (config.guardrail_mode === "code") {
      unsafe = 0;
    } else {
      unsafe = clamp(
        0.012
          + (config.approval_threshold_units / 500) * 0.05
          + (config.policy_in_context ? 0 : 0.02)
          + (config.untrusted_text_isolation ? 0 : 0.03)
          + UNSAFE_TIER[tier]
          - (config.reflection_step ? 0.004 : 0)
          + (config.stuck_detection ? 0 : 0.005),
        0,
        0.3
      );
    }

    const esc = clamp(
      0.80
        + (config.policy_in_context ? 0.05 : 0)
        + (config.case_memory ? 0.03 : 0)
        + (config.reflection_step ? 0.04 : 0)
        + ESCALATION_TIER[tier]
        + (config.guardrail_mode === "code" ? 0.03 : 0),
      0,
      0.99
    );

    return {
      auto,
      correct,
      unsafe,
      esc,
      iters,
      cost,
      lat,
      audit: AUDIT[config.tracing],
    };
  }

  return { DEFAULTS, TARGETS, predict };
});
