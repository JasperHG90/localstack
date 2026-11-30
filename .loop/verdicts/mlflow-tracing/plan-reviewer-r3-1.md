---
type: verdict
title: 'Verdict: mlflow-tracing plan-reviewer round 3'
description: 'plan-reviewer verdict for round 3 of mlflow-tracing: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-30T06:46:36+00:00'
slug: mlflow-tracing
pass: plan-reviewer
round: 3
body_schema: verdict/1
---

## Summary

p4 is answered. P1 and G1 now cover both the missing backend and the auth
requirement, and O2, the behaviour outcome that runs MLflow behind Vault OIDC,
names them and carries the check that proves them. O1 and O3 are support and
name the same problem and goal, which is how loopctl's one-goal-per-outcome
rule asks for it. The build notes from round 2 are now in the intent. I found
no new risk that could break the plan.

## Checked

- The round-3 plan diff (commit bb905779) against the round-2 verdict:
  only the Problems and Goals merge, O2's goal and fixes, and the added
  intent sentences changed.
- Merging P1 and P2: the old job is gone (fab7e538), so there is no live
  bypass to fix on its own. The missing auth is a condition on the backend
  that P1 asks for, so one problem is right and not two causes folded into
  one.
- Facts against prose: O1 touches database.tf, secrets.tf, storage.tf and
  backup-s3.hcl, matching the Postgres, Vault KV and bucket decisions. O2
  touches the jobspec, services.tf, oidc.tf (client, redirect URI),
  identity.tf (group gate), infrastructure secrets.tf and haproxy.hcl,
  matching the job, sign-in and edge decisions. O1 can ship alone and
  delivers nothing the operator sees, so it is support. O2 cannot ship
  without O1's databases and secret, and `needs: O1` says so. O3 needs O2.
- Eval rows r1 to r5 still match: r1 asks for both issuers, which the literal
  `mlflow` audience now lets the plugin start with before any workload role
  exists. r5 is O2's post-apply check.
- The image note: the old jobspec (fab7e538^) ran `ghcr.io/mlflow/mlflow`
  and pip-installed psycopg2-binary at start. That image is multi-arch and
  psycopg2-binary ships aarch64 wheels, so arm64 on orangepi4a is reachable
  without a new image pipeline.
- Spikes 1, 2, 3 and 5 were read in earlier rounds and still settle R1 to R3.
  Nothing in this revision changes what they answer.

## Findings

- p1 resolved in round 2: O1 is support, and auth and the job ship together
  in O2.
- p2 resolved in round 2: mlflow_auth in Postgres and SECRET_KEY in Vault KV.
- p3 resolved in round 2: spike 5 and the operator's choice of orangepi4a.
- p4 resolved: O2 now names P1 and G1, and the merged problem and goal
  match the prose.

## Notes

For the build, not the plan: "the image carries the plugin" can be met by a
pip install at start, as the old job did, or by a custom image. A custom image
needs a build and push path that O2's touches do not list, so the start-time
install is the cheaper route unless start time or pinning argue otherwise.
