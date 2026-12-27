---
type: eval
title: 'Eval: cluster-maintainer-sessions'
description: 'Definition of done for cluster-maintainer-sessions: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T05:10:42+00:00'
slug: cluster-maintainer-sessions
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 6c0d56692c236f6ec465983ec1d45f3cb3fc1a3c9cbcce8a028665ab78cbeede
  at: '2026-12-27T05:10:42+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: every model and embedding call of one conversation carries the same x-session-id, made of the agent, the caller and the conversation, another conversation gets another one, and requests to other services carry none
  Fails when: a call to the gateway lacks the header, two callers or conversations share one, a context ID with odd characters breaks the call, or a client for another service sends the header
- r2: the real gateway, with the rules from gateway.yaml, records question, tool call and result of a history whose assistant message has no content
  Fails when: the recorded messages are missing or differ from those of the same history with empty content
- r3 (judgment): on the live system a question to the orchestrator shows in OpenObserve as a session of each agent that worked on it, with text on every chat call
  Fails when: a chat call of the run has no session or no messages; checked by hand after the merge
- r4 (judgment): the page on OpenObserve's sessions names the cluster maintainer among the callers that send a session
  Fails when: .okf/components/openobserve.md does not say it
- r5: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
