---
type: eval
title: 'Eval: ov-sync-consumer-log-sends'
description: 'Definition of done for ov-sync-consumer-log-sends: 2 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-02T13:21:45+00:00'
slug: ov-sync-consumer-log-sends
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 0e14d956d87b7b58aa614a6947e7c226f700d0f0dc478f698cfb162f62264474
  at: '2026-12-02T13:21:45+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: a write, an upload and a delete driven through the consumer each leave exactly one INFO log line that names the operation and the OpenViking URI
  Fails when: any of the three changes logs no INFO line, logs more than one, or the line does not name the URI it changed
- r2: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
