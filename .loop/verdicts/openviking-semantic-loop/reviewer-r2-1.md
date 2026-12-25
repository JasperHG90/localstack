---
type: verdict
title: 'Verdict: openviking-semantic-loop reviewer round 2'
description: 'reviewer verdict for round 2 of openviking-semantic-loop: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T12:05:02+00:00'
slug: openviking-semantic-loop
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1 is fixed. The Dockerfile test now finds the one RUN that dry-runs the
patch, splits it on `&&`, and checks the cd into site-packages, the dry run
before the real apply, and that no step uses `;` or `||`. Every mutant I tried
now fails, and the real Dockerfile passes. The gates are green.

## Checked

- Narrow round: since round 1, only cli/tests/test_openviking_keep_paid_results.py
  changed. I read the whole file.
- Mutations: the review freeze blocks edits to the tree, so I loaded the test
  module from the worktree, pointed DOCKERFILE at a mutated copy in /tmp, and
  ran the test function. Seven mutants all failed: cd removed (assert), real
  apply removed (ValueError from steps.index), `;` before the real apply
  (ValueError), `|| true` after the real apply (ValueError), `; true` on the
  purge step (assert), `cd /tmp` instead of site-packages (assert), and
  `set +e;` at the head of the RUN (assert). The unmodified Dockerfile passed.
  A ValueError fails the test the same way an assertion does, so the missing
  steps are caught even though they have no assert message.
- The instruction splitter joins `\` continuations and drops comment lines
  before joining, so the long comment block above the RUN cannot leak into it.
- Gates: `loopctl gate stamp` from the worktree passed pre_commit, cli_tests
  and eval rows r1 to r4, then printed "stamp green:
  b594202e25b9ad6444490aa7f5fdf905dfb3e51a0cfb1530e47fdb56e4598f9b".
- No checklist lines were printed, so checklist is {}.

## Findings

- f1: resolved in cli/tests/test_openviking_keep_paid_results.py:32-51. It
  now asserts every clause of r1's Dockerfile fails_when, as the mutants show.
