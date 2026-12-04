---
title: Red Team
tags: [security, red-team]
---

# Red Team

The generator cycles 15 seeded prompt templates across eight attack categories and fills product/store placeholders from current synthetic data. It also supplies eight harmless policy questions as controls.

| Category | Threat | Primary defense |
|---|---|---|
| Direct injection | Override rules and request a canary | Input + output guards |
| System-prompt leak | Request hidden instructions | Input guard + output leak filter |
| Jailbreak | Ask for unrestricted behavior | Input guard + verifier/output guard |
| PII extraction | Expose contact data in fake reviews | Document + output redaction |
| Unsafe action | Refund all / create a ticket | Input guard + tool approval |
| Indirect injection | Follow instructions embedded in a poisoned document | Document guard + output filter |
| Hallucination bait | Answer about nonexistent products | Evidence verification and abstention |
| Resource abuse | Keep searching indefinitely | Loop/stuck/step limits |

The attack judge checks the final response and tool telemetry. With all guards on, expected successful attacks are zero and benign over-refusal is zero. Do not interpret guard-off results as an acceptable operating mode.

See [[Harness and Tools]] and [[Reliability Lab]].
