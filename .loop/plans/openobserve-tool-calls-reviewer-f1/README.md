---
type: plan
title: 'Plan: openobserve-tool-calls-reviewer-f1'
description: Make the tool-call function name a call with no name "tool" and give id-less calls in one reply distinct span ids.
tags:
- plan
- hardening
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T11:19:24+00:00'
slug: openobserve-tool-calls-reviewer-f1
status: draft
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-tool-calls-reviewer-f1

Relayed from: openobserve-tool-calls, reviewer finding f1 in review round 1

## Intent

Reviewer finding f1 on `openobserve-tool-calls`: the fallbacks in
`deployments/applications/openobserve/gen_ai/tool_call.vrl` do not fire.
OpenObserve's VRL turns `to_string(null)` into `""`, not an error
(spike:openobserve-tool-calls-reviewer-f1/1). So a call with no name gets an
empty `gen_ai_tool_name` and the operation `execute_tool `, not `tool`. The
span id is md5(chat span id + call id), so two calls with no id in one reply
get the same span id in every branch. Bifrost sets both fields today, so
nothing is wrong in production yet.

The fix: an empty name becomes `tool`, and the span id hashes the call's index
too, so each branch's row has its own id even when the call has none. The
index placeholder stays in the file once, assigned to a variable. Span ids of
rows already stored do not change, and new rows get new ids, which nothing
reads across time.

The apply pushes the edited text with PUT `/api/default/functions/{name}` to
the 8 functions the running `tool_calls` pipeline already uses. A local run
showed a PUT reaches the next span ingested, with no pipeline change
(spike:openobserve-tool-calls-reviewer-f1/2). The live check after the apply
sends one replayed Bifrost call whose model asks for a tool, then confirms
the push reported 8 function updates and the new row's span id is the new
formula.

## Problems

- P1: In `tool_call.vrl` a tool call with no name gets an empty tool name, and two calls with no id in one reply get the same span id.

## Goals

- G1: Every execute_tool row has a tool name and its own span id, whatever Bifrost leaves out.

## Outcomes

### O1: The function names a nameless call "tool" and gives each call index its own span id, and the running pipeline uses it after the apply
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/openobserve/gen_ai/tool_call.vrl`, `cli/tests/test_openobserve_tool_calls.py`, `.okf/components/openobserve.md`
- checked by: pytest of the function text, the docker test with a nameless and two id-less calls, and a live check after the apply
- seen by: operator

## Could invalidate this plan

- R1: `to_string(null)` might raise in OpenObserve's VRL instead of returning "", which would make the finding wrong and the fix different. Settled by spike:openobserve-tool-calls-reviewer-f1/1: it returns "".
- R2: A PUT to a function might not reach a realtime pipeline that already uses it, so the apply would change nothing live. Settled by spike:openobserve-tool-calls-reviewer-f1/2: the next span after the PUT ran the new text.
