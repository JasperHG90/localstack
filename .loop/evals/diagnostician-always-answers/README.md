---
type: eval
title: 'Eval: diagnostician-always-answers'
description: 'Definition of done for diagnostician-always-answers: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T09:16:55+00:00'
slug: diagnostician-always-answers
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 081507a5ab3f5ddebf4bc7e06d57a62ee22580aa65d8fc634f8a4270add989cc
  at: '2026-12-27T09:16:55+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: when the model calls a tool on its last turn, beside its answer or instead of it, the caller still gets the model's answer, and earlier turns still run their tools
  Fails when: the run ends in an error, the answer is lost, or a tool call on an earlier turn is dropped
- r2: the repository's gates pass
  Fails when: pre-commit, which runs every Go test of the maintainer, or the CLI tests fail
- r3 (judgment): on the board the diagnostician answers a wide question about the cluster
  Fails when: after the update a wide question ends in 'exceeds max iterations' in the diagnostician's log; checked after the deploy
