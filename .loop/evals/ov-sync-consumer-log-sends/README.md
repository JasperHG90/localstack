---
type: eval
title: 'Eval: ov-sync-consumer-log-sends'
description: 'Definition of done for ov-sync-consumer-log-sends: 2 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-02T13:23:20+00:00'
slug: ov-sync-consumer-log-sends
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: f39ed116fc352c0c163ef83a048b6af5d372cc206dcc2f8856133dc5e45c18dd
  at: '2026-12-02T13:23:20+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: a write, an upload and a delete driven through the consumer each leave exactly one INFO line per OpenViking URI changed, naming the operation and the URI; a delete of a path OpenViking did not hold logs nothing
  Fails when: a changed URI has no INFO line or more than one, a line does not name its URI, or a delete that hit a 404 logs a line
- r2: the repository's gates pass
  Fails when: pre-commit, the CLI tests or kmctl check fails
