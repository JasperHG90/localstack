---
type: eval
title: 'Eval: message-the-maintainer'
description: 'Definition of done for message-the-maintainer: 10 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-28T11:05:49+00:00'
slug: message-the-maintainer
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 9b581c3eed6be163423e4e1285eadc6280318327d2fa978b3aa04278e9d01dae
  at: '2026-12-28T11:05:49+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: any caller but the operator gets the last report, and whether work is running, whatever it writes, and no model reads its message
  Fails when: such a caller gets a refusal, an answer without the last report or without the running work, or its message reaches a model or the maintainer
- r2: Hermes can also start a check or the update of one watched component with a fixed request, and gets an answer at once
  Fails when: check or update with a component's name from Hermes starts nothing or waits for the end, or any other text from Hermes starts work or reaches the maintainer
- r3: a caller without a name of its own can start nothing
  Fails when: the shared caller starts a check or an update
- r4: the maintainer itself still refuses Hermes, and the operator can still ask the orchestrator a free question
  Fails when: the maintainer answers Hermes, or the operator's question no longer reaches the orchestrator's model
- r5: agentgateway lets every caller with a valid token reach the orchestrator, shows it the caller's own token or the shared one, and keeps the diagnostician's list of callers
  Fails when: a caller without a token gets in, a known caller is shown the shared token, an unknown one is shown a known caller's, or the diagnostician opens to more callers
- r6: Hermes has a tool ask_maintainer that asks for the report, a check or one update, at one address
  Fails when: the tool calls another address, sends another text, or returns no answer or no plain error when the board is down
- r7: the built images still hold their limits and the local run works from end to end
  Fails when: a test in images_test.py or local_test.py fails
- r8: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
- r9 (judgment): on the live system the operator gets the maintainer's last report through Hermes on Telegram, and another agent's token gets it over A2A
  Fails when: either way gives no report after a check has ended; checked after the deploy
- r10: the operator's fixed requests start work without a model, and every answer of the model ends with a line from code that says what the maintainer is doing
  Fails when: check or update with a component's name from the operator reaches the model or starts nothing, or a model that claims a start without calling a tool gives an answer that does not say that nothing is running
