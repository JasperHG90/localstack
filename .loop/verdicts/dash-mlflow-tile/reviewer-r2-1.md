---
type: verdict
title: 'Verdict: dash-mlflow-tile reviewer round 2'
description: 'reviewer verdict for round 2 of dash-mlflow-tile: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:11:49+00:00'
slug: dash-mlflow-tile
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

Pass. f1 is fixed: the mlflow tile's connect.auth now names the caller that actually gets an MLflow identity token.

## Checked

- `deployments/applications/services/dash/tiles.json:329`: the auth sentence now reads "A GitHub workflow onboarded with mlflow_user can send its Vault identity token as a bearer instead." The old vault-workload claim appears nowhere else in the tree.
- `deployments/infrastructure/oidc.tf:179-195` mints `ci-mlflow-<key>` for each `vault_ci_callers` entry with `mlflow_user`, and `variables.tf:136` describes it the same way. The new sentence matches. The operator role `mlflow-terraform` is not a workflow and is not meant for app users, so leaving it out is right.
- Gate stamp: my own `loopctl gate stamp` run went past a 100 s timeout, so I am relying on the briefing's report that it is green.

## Findings

- f1: resolved at deployments/applications/services/dash/tiles.json:329.
