---
type: plan
title: 'Plan: openobserve-tool-call-payloads'
description: Rebuild the tool-calls SQL so each execute_tool row carries the call's arguments and result, read from the request that sends the result back.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T21:27:07+00:00'
slug: openobserve-tool-call-payloads
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-tool-call-payloads

Relayed from: none

## Intent

The scheduled `tool_calls` pipeline (ticket `openobserve-tool-calls-sql`,
draft ADR 0061) writes one `execute_tool` row per call the model asked for,
read from a chat span's reply. The rows carry no arguments and no result, so
OpenObserve's tool card shows both empty: the v1.2.0 card prints the row's
`gen_ai_input_messages` as Arguments and `gen_ai_output_messages` as Result
(spike:openobserve-tool-call-payloads/1).

This ticket rewrites
`deployments/applications/openobserve/gen_ai/tool_calls.sql` to read the
request that sends the results back instead. In a chat span's
`gen_ai_input_messages` it takes the last assistant message and the
`role: tool` messages after it, pairs each result with its call by id, or by
position where the ids differ (Claude Code), and writes one row per pair with
`gen_ai_tool_call_arguments` and `gen_ai_tool_call_result`, the same two
values in `gen_ai_input_messages` and `gen_ai_output_messages`, the chat span
as parent and its start as the row's time. A call whose result never went
back to the model gets no row. The SQL cuts the history down to that last
assistant message with string functions before it parses anything, so a row
never carries the whole history, which can run to 1 MB.

The push PUTs the changed SQL in place, keeping the run cursor. Calls whose
reply was read before the switch and whose result is read after it get a
second row, once, for a few minutes of traffic. A caller that sends the same
calls and results again in a later span (a retry) also gets a second row; that
was 5 of 1541 results over 7 days, and the docs name it.

It worked when, after the apply and the 10 minute delay, a real Hermes
session with tool calls has exactly one row per paired call, with no two rows
sharing a parent and call id, every row has non-empty arguments and result,
and its tool cards show them.

## Problems

- P1: Tool rows carry no arguments and no result, so every tool card in OpenObserve shows empty Arguments and Result.

## Goals

- G1: Each tool call in a session shows what it was called with and what it returned.

## Outcomes

### O1: Live tool cards show each call's arguments and result, one row per paired call
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O2
- touches: `terraform_data.openobserve_genai_settings`
- checked by: a live check after the apply on a real Hermes session: rows equal the paired calls, no call id twice in the session, non-empty arguments and result, and the fields the tool card reads hold them
- seen by: operator

### O2: The SQL pairs the last call batch with its results and writes both field sets, bounded per span
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/openobserve/gen_ai/tool_calls.sql`, `deployments/applications/openobserve/gen_ai/tool_calls_pipeline.json`, `cli/tests/test_openobserve_tool_calls.py`
- checked by: SQL file tests (reads input messages only, cuts the tail before parsing, writes both field sets, no tokens or model); a docker test on the production image over invented spans (pairs by id in any order, by position when ids differ, skips older history, unanswered calls and trailing user messages, handles a 1 MB history)
- seen by: calling code

### O3: The docs and draft ADR 0061 describe rows with arguments and results
- kind: support
- goal: G1
- fixes: P1
- needs: O2
- touches: `.okf/components/openobserve.md`, `docs/reference/monitoring.md`, `.okf/decisions/0061-openobserve-derives-tool-call-spans-with-one-scheduled-sql-pipeline.md`
- checked by: kmctl check
- seen by: operator

## Could invalidate this plan

- Risk 1: The pipeline's write path might strip the message fields from an `execute_tool` row, or the v1.2.0 tool card might read other fields. Settled by spike:openobserve-tool-call-payloads/1.
- Risk 2: Callers might send other message shapes than the SQL reads. Settled by spike:openobserve-tool-call-payloads/2: Bifrost writes one shape for Hermes, Claude Code and unnamed callers.
- Risk 3: Parsing histories of up to 1 MB every minute might be too slow or too big for OpenObserve's 1536 MB. A first query that numbered the whole history OOM-killed prod once (spike:openobserve-tool-call-payloads/3), and pairing by id alone found nothing for Claude Code (spike:openobserve-tool-call-payloads/4). Settled by spike:openobserve-tool-call-payloads/5: the tail-only SQL takes at most 130 ms per minute over the busiest real hour, with a 706 MB peak of 1536, on the local production image.
- Risk 4: A caller that resends the same calls and results in another span gets two rows for one call, under two parents, which the live check would not see. Settled by spike:openobserve-tool-call-payloads/6: 5 extra rows in 1541 results over 7 days, accepted as a known limit; the live check now demands that no call id repeats in the session.
