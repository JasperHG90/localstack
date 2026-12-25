---
type: plan
title: 'Plan: openobserve-tool-calls-sql'
description: Replace OpenObserve's 8-function realtime tool-call pipeline with one scheduled SQL pipeline that counts every tool call once.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:42:15+00:00'
slug: openobserve-tool-calls-sql
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-tool-calls-sql

Relayed from: none

## Intent

The `tool_calls` pipeline in OpenObserve turns each tool call in a Bifrost chat
span into an `execute_tool` row, so the Session view counts tool calls (ADR
0059). Today it is a realtime pipeline that sends each chat span down 8
branches, one VRL function per call index, so a reply with more than 8 calls
counts 8, and the push keeps 8 copies of
`deployments/applications/openobserve/gen_ai/tool_call.vrl` on the server.

This ticket replaces it with one scheduled pipeline of the same name: every
minute, with a 10 minute delay, it runs one SQL query over the `default` traces
stream and writes one row per call back into `default`. The SQL lives in its
own file, `new:deployments/applications/openobserve/gen_ai/tool_calls.sql`,
which `scripts/openobserve_push_genai_settings.sh` merges into
`deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json` with
`jq --rawfile`. The push deletes the realtime pipeline and the `tool_call_<i>`
functions, then creates the scheduled pipeline with `start_at` set to that
moment, so no span is counted by both. The VRL file goes.

The delay is 10 minutes because a chat span reaches OpenObserve only when the
call ends, and Bifrost can retry a call for about 6 minutes; a span that
arrives after its window was read would never be counted.

It worked when, after the apply, the server holds one enabled scheduled
`tool_calls` pipeline and no `tool_call_<i>` function, and over a window after
the cutover the `execute_tool` rows in `default` match, one for one, the calls
the SQL finds in that window's chat spans: none missing, none doubled.

## Problems

- P1: A chat span with more than 8 tool calls counts only 8, because the realtime pipeline holds one VRL function per call index.
- P2: The tool-call rows come from 8 generated copies of one VRL function and a 21-edge pipeline graph that the push and its tests must keep in step.

## Goals

- G1: The Session view counts every tool call the model asked for, exactly once.
- G2: One SQL file in git defines the tool-call rows, and the push keeps the server in step with it.

## Outcomes

### O1: Every tool call in a chat span becomes one execute_tool row in default, live
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `terraform_data.openobserve_genai_settings`
- checked by: a live check after the apply that the stored rows match, one for one, the calls the SQL finds in a window after the cutover
- seen by: operator

### O2: The SQL file and the scheduled pipeline file exist, and the push swaps the realtime pipeline and its functions for them, once, then writes only what differs
- kind: support
- goal: G2
- fixes: P2
- needs: none
- touches: `new:deployments/applications/openobserve/gen_ai/tool_calls.sql`, `deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json`, `scripts/openobserve_push_genai_settings.sh`, `deployments/applications/services.tf`, `deployments/applications/openobserve/gen_ai/tool_call.vrl`, `cli/tests/test_openobserve_agent_mapping.py`, `cli/tests/test_openobserve_tool_calls.py`
- checked by: tests of the pipeline and SQL files (scheduled, delay 10, no inline SQL, chat spans and reply only, no tokens or messages); a docker test running the SQL on a local OpenObserve at the production digest over invented spans; fake OpenObserve tests: cutover order (realtime pipeline, then functions, then POST with start_at), nothing written on a second run, a PUT with id and version on a change, a refusal when two pipelines share the name, and no root password on any command line; and a test that Terraform passes the SQL and pipeline files, not the VRL file, which is gone. The script's arguments and the Terraform that passes them change in one commit, or every apply fails.
- seen by: calling code

### O3: The docs and a draft decision superseding ADR 0059 describe the scheduled pipeline
- kind: support
- goal: G2
- fixes: P2
- needs: O2
- touches: `.okf/components/openobserve.md`, `docs/reference/monitoring.md`, `.okf/decisions/0059-openobserve-derives-tool-call-spans-from-bifrost-chat-spans-in-an-ingest-pipeline-from-git.md`
- checked by: kmctl check
- seen by: operator

## Could invalidate this plan

- Risk 1: OpenObserve may not let the push turn the realtime `tool_calls` pipeline into a scheduled one, or may refuse to delete functions a pipeline uses. Settled by spike:openobserve-tool-calls-sql/3 (after spike:openobserve-tool-calls-sql/1 and spike:openobserve-tool-calls-sql/2): delete the pipeline, then the functions, then POST; names are not unique, so the push counts them.
- Risk 2: The cutover may count spans twice: a new scheduled pipeline's first window rereads spans the realtime pipeline already counted. Settled by spike:openobserve-tool-calls-sql/4: `start_at` at the cutover makes the first window start there, at the cost of missing calls in spans that straddle the cutover. If the POST fails after the deletes, the apply fails and nothing counts until the next apply, whose `start_at` starts later still; the gap is lost and the docs say so.
- Risk 3: Every window is read once, `delay` after it closes, and a trace's `_timestamp` is the span's start, so a chat span that reaches OpenObserve later than the delay is never counted, every day and not only at the cutover. Settled by spike:openobserve-tool-calls-sql/5: the worst lag on prod is 81 s, and Bifrost's timeouts and retries bound a call at about 360 s, so the delay is 10 minutes.
