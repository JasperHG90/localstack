---
type: eval
title: 'Eval: pre-commit-untracked'
description: 'Definition of done for pre-commit-untracked: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T08:21:59+00:00'
slug: pre-commit-untracked
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 7e4cfbc31d1da36686b2f7e7c828c9185c4a4aad82f7db1e74d303f84d75e0a9
  at: '2026-11-30T08:21:59+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: scripts/pre_commit.sh passes prek every tracked and every untracked non-ignored file that exists on disk, and no ignored file and no tracked file deleted from disk
  Fails when: in a temporary git repo with a stub prek on PATH, the files the stub receives miss the untracked file or include the ignored file or the deleted tracked file, or prek is called with --all-files
- r2: the justfile's pre_commit recipe runs scripts/pre_commit.sh, and the repository's own hooks pass through it
  Fails when: just pre_commit exits nonzero, or the recipe still calls prek run --all-files
- r3: the CLI suite still passes
  Fails when: any test in cli/tests fails
