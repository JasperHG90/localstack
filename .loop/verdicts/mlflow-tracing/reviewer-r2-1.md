---
type: verdict
title: 'Verdict: mlflow-tracing reviewer round 2'
description: 'reviewer verdict for round 2 of mlflow-tracing: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T07:32:27+00:00'
slug: mlflow-tracing
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1 is fixed. The job now runs a derived arm64 image built from a hash-locked
set, and the image I inspected installs exactly that set. f2 is mostly fixed,
but the jobspec comment it named still makes the too-broad claim. The fix also
left two stale lines on the component page (f3). Both are plain doc edits, so
neither blocks. Verdict: fix.

## Checked

- Gates: I ran `loopctl gate stamp` from the worktree. It passed pre_commit,
  cli_tests and eval rows r1 to r4, and printed "stamp green:
  48020ca2ed53ff322cf15dda1f9559366be78e933ee099bb46a52bfcf5a71272".
- f1: I read `Dockerfile.mlflow`, `justfile`, `requirements.in`, the
  services.tf `nomad_job.mlflow` arguments and the `mlflow.hcl` config block.
  The Dockerfile runs `pip install --require-hashes`. The justfile reads both
  tags from services.tf, and `mlflow.hcl` runs `mlflow server` with an args
  list and nothing installed at start. In the local image
  `ghcr.io/jasperhg90/mlflow:v3.18.0-1` (arm64, no entrypoint, CMD python3,
  so `command = "mlflow"` is right), I ran `pip freeze` and `pip check`. All
  101 locked packages are installed at the locked version, nothing else is
  installed, and pip check reports no broken requirements. The image is not
  pushed yet. That has to happen before apply, as the builder said.
- Tests: `test_runs_mlflow_3_with_the_oidc_auth_app` parses command and args,
  and checks that the image tag and `mlflow_base_image` name the same version.
  `test_image_installs_a_hash_locked_plugin` asserts the pin, the
  `--require-hashes` flag and hash entries for the plugin, psycopg2-binary and
  boto3. Both would fail if the fix were undone.
- f2: `docs/reference/edge-routes.md`, ADR 0037's description and
  Consequences, its index line and the component page's "Who gets in"
  section are reworded and accurate. ADR 0037 line 30 still says "every route
  but /health", but it describes the basic-auth spike, not the plugin, so it
  can stay.

## Findings

- f1 (resolved): `deployments/applications/services/mlflow/` builds the
  image from a hash-locked `requirements.txt`. services.tf deploys
  `ghcr.io/jasperhg90/mlflow:v3.18.0-1`, and the jobspec installs nothing at
  start.
- f2 (open, docs, not blocking): `mlflow.hcl` around line 39 still reads
  "/health is the one route the plugin leaves open; every other one answers
  401 to a check." The plugin also leaves sign-in, static files and API docs
  open. f2 named this comment. The job is not applied, so editing it is free.
  Say something like: "/health answers without a credential; the UI and API
  routes answer 401 to a check."
- f3 (open, docs, not blocking): two lines in `.okf/components/mlflow.md`.
  - Lines 42 to 44 still say "the task installs `mlflow-oidc-auth`,
    `psycopg2-binary` and `boto3`, each pinned, at every start". That
    contradicts the new image trap and the jobspec.
  - The trap "The image is ours" says a bump means "`just lock`,
    `just release`, then a new `mlflow_image` tag". The justfile takes its
    tag from services.tf, so following that order pushes over the tag already
    deployed. The order must be: change `mlflow_base_image` and
    `requirements.in`, set the new `mlflow_image` tag, then `just lock` and
    `just release`.

## Notes

- `cli/tests/test_mlflow_tracing.py` has a single blank line before
  `test_runs_on_orangepi4a`. The gates accept it.
