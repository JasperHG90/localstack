---
type: verdict
title: 'Verdict: dash-mlflow-tile plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of dash-mlflow-tile: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T19:48:44+00:00'
slug: dash-mlflow-tile
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Pass. The revision resolves p1 and adds nothing wrong.

## Checked

- `docs/reference/dash.md`: `connect` needs `protocol`, `address`, `auth`, `example`, never a credential value. A tile may carry both `fe` and `connect`; `test_accepts_a_tile_with_both_fe_and_connect` covers that shape, so the parser takes it.
- The auth the plan names matches `deployments/applications/services/mlflow.hcl` (header: browser session, plugin access token as basic auth, or a `vault-workload` identity token as bearer) and `docs/how-to/send-traces-to-mlflow.md` (Tokens tab, email address as username, token as password).
- Eval r1 pins the connect address. r3 checks the auth text and the placeholder rule against the how-to.
- The 2.0 facts still match the prose: O1 touches `tiles.json` and the test, and O2 needs O1. Changing `tiles.json` still changes only `nomad_job.dash`, which matches r2.

## Findings

- p1: resolved.

## Notes

The `connect` block needs a `protocol` field too. The plan describes it as REST plus OTLP over HTTPS, and the parser rejects a block missing a field (`test_rejects_a_connect_block_missing_a_field`), so the build will catch a gap.
