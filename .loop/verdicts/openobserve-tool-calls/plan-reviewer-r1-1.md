---
type: verdict
title: 'Verdict: openobserve-tool-calls plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-tool-calls: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-12T11:01:53+00:00'
slug: openobserve-tool-calls
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Nothing open could break this plan. Both listed risks are settled by spikes that answer them directly on the production image digest. The only route that can add rows is the branched realtime pipeline, and the plan rests on facts the repository and the spike output both confirm. Problems, Goals and Outcomes match the prose.

## Checked

- R1 against spike 1: stdout prints the minified UI classifier, the Session KPI, Tool Hotspots and the server tool SQL. All four key on `gen_ai_operation_name = execute_tool`. Production aggregates over 7 days hold no `execute_tool` span. Hermes and Claude Code chat spans both carry `tool_calls` entries as `{id, name, type, args}`, at most 5 per reply. This settles R1 and supports the plan's claim that the cause is not the input format.
- R2 against spike 2: the stdout and the OpenObserve log show the 8-branch pipeline (`in -> out` plus condition, functions 0..7, condition, out). It keeps every original span once, does not double tokens, parents the rows on the chat span, carries the session id and mapped agent, caps a 10-call reply at 8, and does not loop back through ingest (the leaf node processed 16 records). The failed single-function experiments (array return drops the record, `#ResultArray#` ignored) explain why branches are needed. `files/tool_call.vrl` has the `__INDEX__` placeholder that the plan's VRL file describes.
- Repo claims: `scripts/openobserve_push_genai_settings.sh` exists, pushes the agent mapping and prices, and is run by `terraform_data.openobserve_genai_settings` in `deployments/applications/services.tf` with `triggers_replace = timestamp()`, so it runs on every apply as the plan says. Adding two file arguments there and in the script's argument check is a build detail. `deployments/applications/openobserve/gen_ai/` exists beside `agent_mapping.json`. The repo holds no existing OpenObserve pipeline that the new one would clash with. Both doc targets exist.
- Facts against prose: there is one problem with one cause (no `execute_tool` producer). O1 is a behaviour that ships alone. Its touches cover the two new files, the push script, services.tf and a new test. O2 is support, needs O1, and touches the two docs. G1 names both callers, and the prose shows that the pipeline covers both.

## Findings

None.

## Notes

These are left to the build because building answers them faster. The push script must make functions and the pipeline idempotent. OpenObserve stores a pipeline by id and may refuse to replace a function that a pipeline uses, so the script needs a create, update or replace path like the one it has for prices. A malformed `gen_ai_output_messages` must not fail the batch. The VRL falls back with `??`, and the `in -> out` edge keeps the original either way. The spike checked the Session view count by replaying the UI's rule, not in a browser. The plan's live query after apply covers that.
