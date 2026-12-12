---
type: eval
title: 'Eval: openobserve-tool-calls-reviewer-f1'
description: 'Definition of done for openobserve-tool-calls-reviewer-f1: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T11:27:37+00:00'
slug: openobserve-tool-calls-reviewer-f1
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 2aa2bb88ee0a4ede52a0354a27c6dcd860aca41731f57cf70543ef29cdc2a8c7
  at: '2026-12-12T11:27:37+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: deployments/applications/openobserve/gen_ai/tool_call.vrl still holds the index placeholder once, reads the calls from the reply only, and builds the same execute_tool row fields without tokens, cost, model or messages
  Fails when: the placeholder is missing or repeated, the call is not picked by that index, the function reads gen_ai_input_messages, or the row loses a field or gains a gen_ai_usage, model or messages key
- r2: O1: run by a local OpenObserve Enterprise v1.2.0 at the production digest on an invented chat span, the function for indexes 0 and 1 turns two calls with no name and no id into rows named tool (operation execute_tool tool) with different span ids, and a call with a name and id keeps both; the existing pipeline test still counts 2, 0 and 8 rows
  Fails when: a nameless call gets an empty or other name, two id-less calls in one reply share a span id, a named call loses its name or id, or the pipeline test fails
- r3: O1: the push still creates, updates and leaves alone the functions and the pipeline as before, with the password off command lines
  Fails when: any push test fails
- r4: O1: .okf/components/openobserve.md says a call with no name counts as tool and each call has its own span id, and kmctl check passes
  Fails when: the page does not say so, or kmctl check fails
- r5 (judgment): Live, after the apply from main: the push output says it updated each of tool_call_0..tool_call_7 and nothing else, production lists the 8 functions holding the new text, and a replayed invented session whose model asks for tools gets execute_tool rows whose span ids match the new formula (md5 of chat span id, call id and index); no client content is printed
  Fails when: fewer than 8 functions update, the pipeline is rewritten, a stored function differs from git, or the new rows' span ids follow the old formula
