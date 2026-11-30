---
type: verdict
title: 'Verdict: mlflow-tracing reviewer round 3'
description: 'reviewer verdict for round 3 of mlflow-tracing: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T07:39:35+00:00'
slug: mlflow-tracing
pass: reviewer
round: 3
body_schema: verdict/1
---

## Summary

f3 is fixed. Both stale lines on the component page now match the image
build and the justfile. The f2 comment edit in the jobspec is accurate.
Nothing new is broken. Verdict: pass.

## Checked

- Gates: I ran `loopctl gate stamp` from the worktree. pre_commit, cli_tests
  and eval rows r1 to r4 passed, and it printed "stamp green:
  989a1508a6400c73300e8c6f247fc1aea51c17e94a0024547be9569fe2da7226".
- `.okf/components/mlflow.md` lines 42 to 44 now say the job runs our own
  image with the three packages from a hash-locked set. I grepped the page,
  the how-to and ADR 0037 for "every start" and "at start". The only hit is
  the unrelated `vault-workload` warning trap.
- The "The image is ours" trap (lines 130 to 134) gives the order: change
  `mlflow_base_image` and `requirements.in`, set a new `mlflow_image` tag,
  then `just lock` and `just release`, then apply. The justfile reads both
  tags from `services.tf` (lines 12 and 15), so this order builds and pushes
  the new tag and leaves the deployed one alone.
- `deployments/applications/services/mlflow.hcl` lines 40 to 41 now read
  "/health needs no credential. The UI and the API answer 401 to a check."
  That is true and drops the too-broad "one route" claim.

## Findings

- f1 (resolved): resolved in round 2. The job runs the hash-locked image
  built in `deployments/applications/services/mlflow/`. This round did not
  touch it.
- f2 (resolved): the comment at `mlflow.hcl` lines 40 to 41 now makes only
  the true claim.
- f3 (resolved): fixed at `.okf/components/mlflow.md` lines 42 to 44 and
  130 to 134, as described under Checked.

## Notes

- `.okf/components/mlflow.md` line 44 is now 91 characters, past the 80
  character prose wrap. The gates accept it. Rewrap it when the page is next
  touched.
