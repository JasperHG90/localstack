---
type: verdict
title: 'Verdict: move-mlflow-to-applications plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of move-mlflow-to-applications: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-05T20:38:58+00:00'
slug: move-mlflow-to-applications
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

Fail on two findings. Nothing in the folder is read by Terraform: `secrets.tf:399`, `services.tf:614` and `storage.tf:61` only name it in comments outside heredocs, so the whole folder can move and the 'stays: nothing' premise holds. The Dockerfile's two `COPY` sources (`requirements.txt`, the patch) move with it.

## Checked

- `mlflow.hcl:61` names `services/mlflow/` in a jobspec comment; stays stale by rule.
- Decision 0038 is `status: draft`, not accepted, so its body may simply be edited; a Corrections line is harmless either way.
- The relative paths in the justfile (`../../../../.devcontainer/.env`, `../../services.tf`) become `../../.devcontainer/.env` and `../../deployments/applications/services.tf`, as in ov-sync-consumer's justfile.

## Findings

- p1: cli/tests/test_mlflow_tracing.py reads the image folder through `IMAGE_DIR`; not in scope, pytest gate fails.
- p2: eval r2 does not run the justfile's tag lookup.
