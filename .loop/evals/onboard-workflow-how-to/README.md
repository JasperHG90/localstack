---
type: eval
title: 'Eval: onboard-workflow-how-to'
description: 'Definition of done for onboard-workflow-how-to: 4 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-05T08:21:57+00:00'
slug: onboard-workflow-how-to
signoff:
  signer: delegated:jasperginn@gmail.com/agent
  hash: 2383b30dcf98490f344624841c99b5f6b69c4533c81129081f2ef9306be0323a
  at: '2026-12-05T08:21:57+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the new how-to has the how-to skeleton: How to title, four H2 sections in order, numbered steps
  Fails when: test_how_to_skeleton fails
- r2: kmctl check passes with the new page in the how-to index
  Fails when: kmctl check exits nonzero
- r3 (judgment): the page is written for an agent in another repository: what to send the operator (repo, workflow file, sync docs, folders), the role key it gets back, the caller workflow pinned to a localstack SHA, and the first-run errors; every path, input, action name and error string it names exists in this repository
  Fails when: the page tells the reader to edit this repository's Terraform, or names a path, input or error string that does not exist
- r4: the authenticate and ov-sync how-tos link to the new page
  Fails when: either page lacks a link to the new page
