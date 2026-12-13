---
type: plan
title: 'Plan: openobserve-agent-memory'
description: Give the live OpenObserve AI agent enough memory to answer a question, and enough guard-banner time to survive a restart.
slug: openobserve-agent-memory
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:42:13+00:00'
---

# openobserve-agent-memory

## Intent

openobserve-bifrost-llm landed and was applied on 2026-12-11. The
openobserve-agent job ran on jetson-orin-nano with `memory = 990` and
`memory_swap = "990m"`, and its deployment turned healthy. OpenObserve
reported `ai_enabled: true` and `ai_assistant: enabled` with no license key.
After the failure below, the operator turned AI off until a lighter agent
ships: the agent job, its firewall entry and OpenObserve's agent wiring are
removed and `O2_AI_ENABLED` is `"false"`. The Bifrost key and both Vault
secrets stay.

The first real question failed. The kernel OOM-killed opencode inside the
agent's cgroup (`oom_kill 1`, opencode anon-rss 786 MiB) right after the
agent registered the `o2` MCP server, before any model call (`llm_calls=0`).
Spikes 8 and 9 peaked at 894 MiB under 990 against a fake gateway and an
empty OpenObserve. The live tool list and data are larger. R6 named this
margin as the open question.

Two more findings from the live start:

- Without `memory_swap`, the 990 MB cap limited RAM only and the agent
  pushed 4 GB into swap. Fixed inline in 400d98531.
- The guard banners arrived 290 s into the 300 s
  `O2_OPENCODE_GUARD_BANNER_TIMEOUT`. Each start reinstalls the npm plugins,
  so a slower start fails.

jetson has about 5 MB of Nomad memory left once the watcher runs, and
firebat has no unallocated CPU, so more memory means moving or shrinking
another job, or moving the agent. That choice is the operator's.

## Turning it back on

1. Restore the jobspec: `git show 400d98531:deployments/applications/services/openobserve-agent.hcl`
   (the version with `memory_swap`; first added in `b485ad18b`).
2. Restore `nomad_job.openobserve_agent` and the `openobserve_agent` firewall
   entry in `deployments/applications/services.tf`, as in `b485ad18b`.
3. In `services/openobserve.hcl`, set `O2_AI_ENABLED = "true"` and
   `O2_AGENT_URL`, and render `O2_AI_INTERNAL_SECRET` from
   `default/openobserve/agent` in a `template` block, with the `agent_url` and
   `agent_secret` templatefile vars, as in `b485ad18b`.
4. Restore the tests `b485ad18b` added to `cli/tests/test_openobserve.py`,
   in place of the AI-off tests.
5. First give the agent more memory than 990 MB and raise
   `O2_OPENCODE_GUARD_BANNER_TIMEOUT` well above 300.

## Problems

- The assistant cannot answer: opencode needs more than 990 MB with the
  live OpenObserve.
- A restart can miss the 300 s guard-banner window.

## Goals

- A question and an AutoInvestigate run complete live, with Bifrost
  logging the calls on the `openobserve` key as ollama/deepseek-v4.1-flash.
- The guard timeout leaves a wide margin over the measured start.

## Outcomes

- To be written when promoted.
