---
type: eval
title: 'Eval: maintainer-reports-to-hermes'
description: 'Definition of done for maintainer-reports-to-hermes: 10 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-28T09:21:56+00:00'
slug: maintainer-reports-to-hermes
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 6c66e4c6974b93a233efecc3e289ceb2600c2b28b99f89c9405635a5cbb44860
  at: '2026-12-28T09:21:56+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: when a piece of work of the maintainer completes, fails, is lost or does not start on schedule, the orchestrator sends one signed report with what ran, when, how it ended and what was filed, or in a dry run what would have been
  Fails when: no report or more than one is delivered for a piece of work, its signature does not verify, an end state is missing or wrong, or a dry report does not name the component and versions of an update and the component of an issue
- r2: the report holds no text that a model wrote and no text of an error
  Fails when: a title, body or summary of the maintainer's model, a text of a release note, or the text of an error is in the report
- r3: a report that Hermes refuses is sent again with a new id, one without an answer with the same id, and one not delivered in an hour is given up with a log line and a count
  Fails when: against a webhook that remembers ids as Hermes does, also after a failed delivery, one failure loses the report or a lost answer delivers it twice, or the orchestrator keeps sending without end
- r4: the orchestrator's metrics count the maintainer's work by how it ended, and Prometheus keeps that metric
  Fails when: a piece of work ends or does not start without a count, or the keep rule drops the metric
- r5: the maintainer's model calls carry a session that starts with cluster-maintainer/
  Fails when: a served task or a scheduled check carries another prefix
- r6: Hermes delivers the report without running a model, takes only signed requests on loopback, and agentgateway passes on that one exact path and method
  Fails when: the route lacks deliver_only, its pinned signature or its mirror, the listener is not on loopback, or the gateway passes on another path or method of that port
- r7: the built images still start and hold their limits with the new setting, and the local run works from end to end
  Fails when: a test in images_test.py or local_test.py fails
- r8: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
- r9 (judgment): on the live system the operator gets a report on Telegram after a check, and Hermes can answer a question about it
  Fails when: no report arrives after a check that the operator starts, or Hermes does not know of it; checked after the deploy
- r10: one run has room for the 12 items that the check of 2026-12-28 found, still has a limit, and the report names what found no room
  Fails when: a run files fewer than 12 items, files without a limit, or drops what is over the limit without naming it in the report
