---
type: eval
title: 'Eval: cluster-maintainer-metrics'
description: 'Definition of done for cluster-maintainer-metrics: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T03:55:03+00:00'
slug: cluster-maintainer-metrics
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 361801212d32adcc63c27f573fbdf3c280389317d2fb91e5fe01ab0a435a553c
  at: '2026-12-27T03:55:03+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: GET /metrics on an agent counts finished tasks per caller and result, with the seconds they took, and holds no question, answer or token
  Fails when: a failed task counts as completed, a duration is missing, a caller's name that is not in the callers file appears, or text of a question appears
- r2: the playbook installs node_exporter and lets only Prometheus's node reach it, lets only that node and agentgateway's reach the agents' ports, and Prometheus scrapes the board and both agents
  Fails when: another address may connect, or a scrape target differs from the board's address and ports
- r3: agentgateway passes no request for /metrics
  Fails when: a rule of the two routes would let GET /metrics through
- r4: OpenObserve gets the boot times and the task counts, each read by a dashboard or an alert, and an alert fires when an agent is down
  Fails when: the list of shipped metrics and the metrics that dashboards and alerts read differ, or no alert reads up of the agents' job
- r5 (judgment): on the live system Prometheus scrapes the board and both agents, another node cannot connect to port 9100 of the board, and the diagnostician answers from the boot time when ubuntu last started
  Fails when: a target is down, the port answers another node, or the answer is wrong; checked by hand on the live system
- r6 (judgment): the docs say that the board is watched and list the new alert, and no page still says that nothing watches it
  Fails when: a page states as fact something the change made false; an accepted decision gets a dated correction
- r7: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
