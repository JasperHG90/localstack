---
type: plan
title: 'Plan: openobserve-tool-calls'
description: Make OpenObserve's Session view count the tool calls in Bifrost's chat spans, through an ingest pipeline pushed from git.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T10:42:39+00:00'
slug: openobserve-tool-calls
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-tool-calls

Relayed from: none

## Intent

On 2026-12-12 the operator saw "0 Tool calls" and "No Tool Calls In This
Session" in OpenObserve's Session view for Hermes sessions. Bifrost's logs
for the same session show the model's tool calls, such as the viking_* tools.

OpenObserve v1.2.0 counts a tool call only as a span whose
`gen_ai_operation_name` is `execute_tool`. The Session view KPI, Tool Hotspots
and the server's tool SQL all filter on that operation, and no setting maps
anything else onto it (spike:openobserve-tool-calls/1). No producer in the
cluster sends such a span: production held none in 7 days. Claude Code
sessions show 0 as well, so the cause is not the Chat Completions format.
Bifrost writes both callers' `gen_ai.output.messages` in one shape, with
`tool_calls: [{id, name, type, args}]` on each message.

The fix is an OpenObserve realtime pipeline on the `default` traces stream,
pushed from git (spike:openobserve-tool-calls/2). It keeps every span
unchanged. For each chat span with tool calls it adds one `execute_tool` row
per call. The row sits in the chat span's trace, with the chat span as its
parent, the tool name and call id, the session id and the agent, and no
tokens, cost or messages. A VRL function cannot fan one record out in a
traces pipeline, so the pipeline copies each chat span down 8 branches, and
branch i turns tool call i into a row. The files are
`new:deployments/applications/openobserve/gen_ai/tool_call.vrl` (the function,
with the index as a placeholder) and
`new:deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json`.
`scripts/openobserve_push_genai_settings.sh` pushes them on every apply of
the applications root, as it pushes the agent mapping today.

What the count means:

- It counts tools the model asked for in its reply, not tools that ran. A
  call that Hermes refused or that failed still counts, and a reply that asks
  for the same tool twice counts twice.
- Each call in a reply counts once, because the pipeline reads only the
  reply (`gen_ai.output.messages`), never the history the next request
  resends. A reply with more than 8 calls counts 8. Production replies asked
  for at most 5.
- Only spans ingested after the first push get rows. Older sessions stay at
  0.

Routes ruled out, cheapest first:

- An OpenObserve setting: none exists for tool calls (spike 1).
- An Alloy OTTL transform: OTTL cannot add a span, and setting the chat span's
  operation to `execute_tool` would remove its LLM turn, tokens and cost from
  the session.
- A Bifrost setting: Bifrost's binary holds the `execute_tool` and
  `gen_ai.tool.call.*` names, most likely for tools it runs itself through
  its MCP gateway. Hermes runs the viking_* tools in process, so Bifrost
  never sees them run. Production holds no `execute_tool` span from Bifrost.
- Hermes sending `execute_tool` spans would count tools that actually ran,
  with real durations. But it needs a new Hermes plugin, trace propagation
  into Bifrost so the spans join the right trace, and it still leaves Claude
  Code at 0. The pipeline covers both callers with config only.

The pipeline is also cheaper than the Alloy route the ask suggested, because
it is the only one that can add rows, and it lives in git beside the agent
mapping. It is `terraform_data.openobserve_genai_settings` that applies it,
the one resource this ticket targets.

Success: after the apply, a new Hermes session whose model asked for tools
shows a tool call count above 0 in OpenObserve, checked live by querying the
session's traces for `execute_tool` rows.

## Problems

- P1: OpenObserve's Session view and Tool Hotspots count only `execute_tool` spans, and nothing in the cluster sends one, so every session shows 0 tool calls although Bifrost's chat spans hold the tool calls the model asked for.

## Goals

- G1: The Session view shows how many tools the model asked for in each Hermes and Claude Code session, with the tool names in Tool Hotspots.

## Outcomes

### O1: Each tool call in a Bifrost chat span gains an execute_tool row in OpenObserve, pushed from git on every apply
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/openobserve/gen_ai/tool_call.vrl`, `new:deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json`, `scripts/openobserve_push_genai_settings.sh`, `deployments/applications/services.tf`, `new:cli/tests/test_openobserve_tool_calls.py`
- checked by: pytest of the files and of the push script against a fake OpenObserve, a local run of the pushed pipeline on the production image, and a live query after the apply
- seen by: operator

### O2: The docs and knowledge say what the tool count means and how to check it
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `docs/reference/monitoring.md`, `.okf/components/openobserve.md`
- checked by: kmctl check and the doc reviewer
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve might count tool calls some other way, or offer a setting that maps them, which would make a pipeline the wrong fix. Settled by spike:openobserve-tool-calls/1: only `execute_tool` spans count, no setting maps them, and production's chat spans from both callers hold `tool_calls` in one shape.
- R2: A realtime pipeline on the traces stream might be unable to add rows, or might drop or double the spans it passes. Settled by spike:openobserve-tool-calls/2: a pipeline with 8 branches adds one row per call (up to 8), keeps every span once, leaves tokens and the session's trace count unchanged, and the session's traces then hold the rows the Session view counts.
