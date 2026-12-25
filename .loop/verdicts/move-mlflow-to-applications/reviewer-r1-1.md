---
type: verdict
title: 'Verdict: move-mlflow-to-applications reviewer round 1'
description: 'reviewer verdict for round 1 of move-mlflow-to-applications: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-05T21:16:50+00:00'
slug: move-mlflow-to-applications
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The move is clean. All six files moved by git mv with no content change except the justfile's three relative paths and the README's link and new Where it runs table. Nothing Terraform reads moved, the only .tf edits are two HCL comments, and no jobspec or heredoc text changed. Pass.

## Checked

- Diff against main read in full: renames are 100% for Dockerfile.mlflow, the patch and both requirements files. The justfile differs only in the dotenv path and the two services.tf lookups.
- services.tf:614 is a `#` line comment inside the templatefile vars object expression, not inside a string or heredoc. HCL drops it at parse time, so it cannot reach nomad_job.jobspec. secrets.tf:399 is a `###` comment above a resource. `terraform fmt -check -recursive deployments/applications` passes. The only changed lines under deployments/ are those two comments, so no plan diff is possible.
- `just show` from applications/mlflow prints ghcr.io/jasperhg90/mlflow:v3.18.0-2 and ghcr.io/mlflow/mlflow:v3.18.0 (r2). `just --dry-run lock` resolves to `uv pip compile requirements.in ...` in the folder, where requirements.in sits. dotenv-filename ../../.devcontainer/.env matches applications/dash/justfile and points at the primary checkout's .devcontainer/.env from that depth. It is gitignored, so it is absent in the worktree, which matches dash.
- `uv run --directory cli pytest tests/test_mlflow_tracing.py`: 41 passed. IMAGE_DIR now points at applications/mlflow, and the tests read requirements, Dockerfile, patch and justfile from there, so a file left at the old path would fail them (r1).
- r4 (judgment): `git grep services/mlflow/` outside .loop finds only mlflow.hcl:61, a jobspec comment left stale on purpose as the rule asks. The remaining services/mlflow hits are all services/mlflow.hcl, which did not move. ADR 0038 has `status: draft`, and only its two sources entries changed, so no accepted record was rewritten. No heredoc or jobspec changed.
- README: the ../../.okf/components/mlflow.md link resolves. The recipes listed match the justfile (show, lock, build, verify, push, release). The Where it runs table names nomad_job.mlflow, mlflow.hcl and random_password.mlflow_internal_gateway_token, and all of them exist.
- I did not run gate_stamp, as the briefing asked.

## Findings

None.
