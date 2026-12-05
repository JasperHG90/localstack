---
type: plan
title: 'Plan: move-mlflow-to-applications'
description: Move mlflow's application code from deployments/applications/services/mlflow/ to applications/mlflow/ with its own README and justfile, leaving the files Terraform reads beside the jobspec.
slug: move-mlflow-to-applications
epic: apps-to-applications
depends_on: [move-dash-to-applications]
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T20:32:35+00:00'
---

# move-mlflow-to-applications

Relayed from: none

## Intent

Application code sits under `deployments/applications/services/`, mixed with
the jobspecs. The operator wants it under `applications/<app>/`, the way
`applications/ov-sync-consumer/` is, each app with its own README and
justfile. The jobspecs and every file Terraform reads at apply time stay in
`deployments/applications/services/` (operator, 2026-12-05).

This ticket moves `deployments/applications/services/mlflow/` (Dockerfile.mlflow, requirements.in and .txt, the gateway-token patch, justfile, README) to `applications/mlflow/`. What stays: nothing that Terraform reads; the folder goes away if nothing remains.

Its justfile's `dotenv-filename` and services.tf tag lookup get new relative paths. The tests stay in `cli/tests/`: `cli/tests/test_mlflow_tracing.py` sets `IMAGE_DIR` to the old folder and reads the moved files through it, so it points at `applications/mlflow/`.

Every reference to the old paths is updated: `.okf/components/mlflow.md`, comments in `deployments/applications/services.tf` and `deployments/applications/secrets.tf` outside heredocs; decision record 0038, a draft, is edited in place. Text inside a
heredoc or a jobspec is not edited (`.claude/rules/terraform-file-layout.md`),
so no Nomad job changes and nothing is applied. `git mv` keeps history.
The app gets a README in the shape of `applications/ov-sync-consumer/README.md`
(what it is, its recipes, where it runs) when it has none.

Outcome: `just --justfile applications/mlflow/justfile` lists its recipes and its tag lookup prints both tags from `deployments/applications/services.tf`, and every `COPY` source exists under `applications/mlflow/`, `scripts/tf_validate.sh` passes, and
`git grep 'services/mlflow/'` finds only files that stayed and text inside
heredocs or jobspecs.

## Problems

- P1: mlflow's application code lives under deployments/applications/services/ instead of applications/mlflow/, without a README and justfile of its own.

## Goals

- G1: Each app's code, build and docs live in one folder under applications/, apart from what Terraform deploys.

## Outcomes

### O1: mlflow's code builds and tests from applications/mlflow/ and no reference points at the old path
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/mlflow/`, `applications/mlflow/`, `cli/tests/test_mlflow_tracing.py`, `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `deployments/applications/storage.tf`
- checked by: `just --justfile applications/mlflow/justfile` lists its recipes and its tag lookup prints both tags from `deployments/applications/services.tf`, and every `COPY` source exists under `applications/mlflow/`
- seen by: operator

## Could invalidate this plan

- none
