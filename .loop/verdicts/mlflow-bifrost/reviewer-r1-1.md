---
type: verdict
title: 'Verdict: mlflow-bifrost reviewer round 1'
description: 'reviewer verdict for round 1 of mlflow-bifrost: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-30T12:35:58+00:00'
slug: mlflow-bifrost
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. The mlflow virtual key is Ollama-only. Its value goes to default/mlflow/bifrost. The job loads it as OPENAI_API_KEY from a Vault template, with OPENAI_BASE_URL in env. The routing rule sits at priority 9, between the hand-made rules and the passthrough. The gates are green on my own run. Two non-blocking docs findings remain: a misplaced comment and the missing user doc. Verdict: fix.

## Checked

- Gates: `loopctl gate stamp` from the worktree: pass pre_commit, cli_tests, and rows r1 to r4; "stamp green: d99a1d2f218e35d93ff73567b7e633fd5bcefa3ed12ccaea80097d86760f91c7".
- Vault policy: the job's task has `vault {}` and uses the shared nomad-workloads policy (bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2). That policy grants read on secret/data/<namespace>/<job_id>/*. For job `mlflow` in `default`, that covers secret/data/default/mlflow/bifrost. The template takes its path from `vault_kv_secret_v2.mlflow_bifrost.path`, the same way as the db and config secrets.
- Bifrost config JSON: I pulled the config.json heredoc out of services/bifrost.hcl with a script in /tmp. It parses as JSON with no `{{`. The rules sort as mlflow-detect-issues 9, not-router-passthrough 10, then router tiers 11 to 13, with no duplicate priority and none at 0 to 3. The CEL string escapes are correct.
- OPENAI_BASE_URL matches the Bifrost endpoint the other clients use (services.tf bifrost_ready endpoint, openviking ov.conf.json).
- r1 tests (cli/tests/test_mlflow_tracing.py): the key test checks provider list == ["ollama"]. The Vault test checks name under default/mlflow/ and the `bifrost_virtual_key.mlflow.value` reference. The job test checks the key is absent from env, appears once as a Go template, and that OPENAI_BASE_URL equals the Bifrost /v1. The routing test checks the exact CEL, the exact target, and priority 4 to 9. Each fails_when clause is asserted. The job test does not check that the template reads the mlflow_bifrost path specifically. That is a small gap, covered by the services.tf wiring I read.
- Router test change (cli/tests/test_bifrost_router.py): it removes rules whose CEL starts `virtual_key_name == "<non-router>"` from the passthrough and tier checks, and asserts they run before the passthrough. The passthrough and tier checks for the router key are unchanged and still pin TIERS. The weakening is narrow. A rule like `virtual_key_name == "x" || virtual_key_name == "router"` would slip past the tier-shape check, but nothing like that exists. I accept it.
- r5 is a judgment row for after apply. I did not run it. The builder's plan (3 add, 3 change, 1 destroy, with openviking from the separate landed ticket) matches the shape r5 expects for this ticket.
- Docs: .okf/components/bifrost.md and mlflow.md agree with the code and with spikes 1, 3 and 5 as the plan cites them.

## Findings

- f1: in services.tf, the comment above `bifrost_virtual_key.mlflow` describes the kmctl CI key (GitHub secret, three named models). It now describes the wrong resource, and kmctl_ci lost its comment. A plain move fixes it.
- f2: there are no user docs for judges or Detect Issues, although the plan lists the how-to under touches. The instructions a user needs exist only in .okf. A reference entry or a separate how-to fits the docs-layout rule better than adding to the tracing how-to.

## Notes

The `depends_on = [bifrost_virtual_key.mlflow]` on the KV write is redundant with the value reference but harmless. Line 159 of bifrost.md runs past 80 columns. The file already has many longer lines.
