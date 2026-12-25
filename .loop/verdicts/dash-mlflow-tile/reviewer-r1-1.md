---
type: verdict
title: 'Verdict: dash-mlflow-tile reviewer round 1'
description: 'reviewer verdict for round 1 of dash-mlflow-tile: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:05:30+00:00'
slug: dash-mlflow-tile
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

Fail on one finding. The tile is in the right group with the right job, node, fe and address, the test pins it, and the deployed dash jobspec carries it. But the connect block's `auth` text tells a Nomad job to send a Vault identity token as a bearer, and no Nomad job can mint one, so r3 fails.

## Checked

- Diff: `git diff --cached` in the worktree. tiles.json is pure additions (one tile after `ov-dash` in `agentic`). test_tiles.py adds `mlflow` to `EXPECTED_TILES` and a test pinning job/node, fe url and connect address.
- Gates, re-run by me: `loopctl gate stamp` printed `pass gate pre_commit`, `pass gate cli_tests`, `pass eval-row r1`, `stamp green: 221b2bae2f2cd814677ef42f42fa2e110cf5a744f73a28711363043247625f1b`. `tests/test_tiles.py`: 29 passed.
- r1: `test_shipped_tiles_match` (line 219) compares the full group-to-keys map, so a missing tile, wrong group or wrong order fails; the new test asserts job `mlflow` on `orangepi4a`, `fe.url`, and `connect` present with the address. It asserts the row's fails_when.
- r2 (judgment): accepted. `nomad job status dash` shows alloc d9a4f77b at version 16 running, deployment healthy, submitted 2026-12-05 20:55. `nomad job inspect dash` contains `mlflow.lab.orangecluster.nl`. The backend reads `/local/tiles.json`, which dash.hcl renders from that jobspec's template, so a healthy alloc of that version serves the tile; the page check (403 from this host, and `nomad alloc fs` also 403) adds little over that. The extra dash.hcl comment change is inside `nomad_job.dash`, so the plan still touched only that resource; it came from unapplied main commit 2a5d4c90 and is comment-only. Enough for r2.
- r3 (judgment): the basic-auth half matches docs/how-to/send-traces-to-mlflow.md (Tokens tab, email as username, token as password) and the mlflow.hcl header. The example uses `<your email>` and `<access token>` placeholders, no credential. The bearer half is wrong: see f1.
- Consistency: docs/reference/dash.md (`fe` and `connect` both for a service with a UI and an API, never a credential value) holds. No doc enumerates the agentic tiles, so nothing else went stale.

## Findings

- f1 (open, blocking): the `auth` string says "A Nomad job can send a Vault identity token from the vault-workload provider as a bearer instead." The only Vault identity-token roles with audience `mlflow` are `mlflow-terraform` (operator-only, deployments/infrastructure/oidc.tf:222) and `ci-mlflow-<key>` for GitHub workflows listed in `var.vault_ci_callers` with `mlflow_user` (oidc.tf:186). .okf/components/mlflow.md's credential table says the same. No Nomad job has a role or policy to mint one, and send-traces-to-mlflow.md step 3 tells a Nomad job to use an access token templated from Vault into `secrets/`. A reader running a Nomad job who follows the tile gets 401. Fix: say the bearer path is for a GitHub workflow set up with `mlflow_user` (link-free text, e.g. "A GitHub workflow with an mlflow_user CI role can send a one-hour Vault identity token as a bearer instead"), or drop the sentence. The plan's wording ("a vault-workload identity token as a bearer") never said Nomad job; the implementer added it.

## Notes

Pinning `"Bearer"` or `"basic auth"` in the new test is optional; r3 is a judgment row.
