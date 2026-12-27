---
type: eval
title: 'Eval: hermes-asks-diagnostician'
description: 'Definition of done for hermes-asks-diagnostician: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T05:56:10+00:00'
slug: hermes-asks-diagnostician
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: bb7de2f65159ce0e99ee23acabc45577a174326e52fd64cf0aa0ff9f8df5fc4f
  at: '2026-12-27T05:56:10+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Hermes's config names one agent, the diagnostician, at the sidecar's port and the gateway's path for it, waits as long as the diagnostician may take, and gives the a2a toolset to Telegram but not to the platforms email and a2a
  Fails when: the address does not match the sidecar's port or the gateway's route, hermes is not among the route's callers, another agent is named, the toolset is missing on Telegram, or tasks from other agents or email get it
- r2: the real sidecar rewrites the address on an agent's card to its own and sends a call to that address on with the token, while a model call still passes with the token
  Fails when: the card keeps the public address, or a call or a model call arrives without the token
- r3: only Hermes's sidecar has the A2A route, and the configs of the other jobs' sidecars render as before
  Fails when: another job's sidecar gets the route or changes
- r4 (judgment): on the live system Hermes, asked on Telegram, answers with a diagnosis from the diagnostician
  Fails when: no call from Hermes on /a2a/cluster-diagnostician with status 200 shows in the gateway's log after the operator asks; checked after the merge
- r5 (judgment): the reference page and the knowledge pages say how Hermes calls the diagnostician and who cannot
  Fails when: docs/reference/llm-gateway.md, .okf/components/hermes.md or .okf/components/agentgateway.md does not say it
- r6: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
