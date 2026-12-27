---
type: eval
title: 'Eval: hermes-asks-diagnostician'
description: 'Definition of done for hermes-asks-diagnostician: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T06:02:09+00:00'
slug: hermes-asks-diagnostician
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: ed2a82b4e9bb6112f3b118deaafc8b01da4fbe693e12b06a8729c77f8ba5241b
  at: '2026-12-27T06:02:09+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Hermes's tool ask_diagnostician sends a question to the diagnostician's address on Hermes's sidecar and returns its answer, tells the model about a failure in words, and ignores any address the model gives
  Fails when: the question goes elsewhere or lacks the A2A version, the answer or the failure's text is lost, or an argument changes the address
- r2: the Hermes job loads the plugin, waits longer for a tool than a diagnosis may take, and no platform gets upstream's open a2a toolset
  Fails when: the plugin is not mounted, copied or enabled, a tool limit is 570 seconds or less, or a platform lists a2a
- r3 (judgment): on the live system Hermes, asked on Telegram, answers with a diagnosis from the diagnostician
  Fails when: no call from Hermes on /a2a/cluster-diagnostician with status 200 shows in the gateway's log after the operator asks; checked after the merge
- r4 (judgment): the reference page says how to ask through Hermes, and the page on Hermes says why upstream's A2A tools stay off
  Fails when: docs/reference/llm-gateway.md or .okf/components/hermes.md does not say it
- r5: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
