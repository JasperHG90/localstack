---
type: verdict
title: 'Verdict: mlflow-removal reviewer round 3'
description: 'reviewer verdict for round 3 of mlflow-removal: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-08T15:57:19+00:00'
slug: mlflow-removal
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

f4 is fixed. In `.okf/components/mlflow.md` the ufw bullet now ends at "on orangepi4a." on line 52. Line 53 is blank, and the pg_dumpall paragraph starts on line 54 as its own paragraph. My own stamp is green on the same fingerprint the implementer reported, so the verdict is pass.

## Checked

- gate_stamp mlflow-removal (my run): green, fingerprint 8dd455cf…. pre_commit, cli_tests and rows r1, r6, r2 (29 tests), r3 (4 tests plus kmctl check) and r4 (28 tests) all passed, none from cache. loopctl deferred its state commit again because of the unstaged `.okf/proposals/index.md` in the primary checkout, which is outside this ticket's worktree.
- f4: I read lines 44 to 60 of mlflow.md in the worktree. The bullet list ends at line 52, a blank line follows, and the paragraph about the pg_dumpall dumps, the GCS mirror and the kmctl caller renders apart from the list. The wording of that paragraph matches what I read in round 2. Only its line breaks changed.
- Nothing else changed: the stamp fingerprint moved only from d46066bd… to 8dd455cf…. The staged file list matches round 2, and every row and gate still passes. No round-2 tree is kept to diff against byte for byte, so this check rests on the rows and on reading the touched section.

## Findings

- f1 resolved in round 2: the ufw step is still in "What remains" (lines 50 to 52).
- f2 resolved in round 2: the KV purge text is unchanged.
- f3 resolved in round 2: unchanged.
- f4 resolved: a blank line now sits before "The nightly `pg_dumpall` dumps" at .okf/components/mlflow.md:53.

## Notes

Line 55 of mlflow.md is 100 characters long. It ends with the GCS backups link, but the words before the link could still wrap to 80 columns. It renders correctly and no gate checks it, so it does not stop this ticket.
