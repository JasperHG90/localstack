---
type: plan
title: 'Plan: move-registry-ui-to-applications'
description: Move registry-ui's application code from deployments/applications/services/registry-ui/ to applications/registry-ui/ with its own README and justfile, leaving the files Terraform reads beside the jobspec.
slug: move-registry-ui-to-applications
epic: apps-to-applications
depends_on: [move-dash-to-applications]
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T20:31:48+00:00'
---

# move-registry-ui-to-applications

Relayed from: none

## Intent

Application code sits under `deployments/applications/services/`, mixed with
the jobspecs. The operator wants it under `applications/<app>/`, the way
`applications/ov-sync-consumer/` is, each app with its own README and
justfile. The jobspecs and every file Terraform reads at apply time stay in
`deployments/applications/services/` (operator, 2026-12-05).

This ticket moves `deployments/applications/services/registry-ui/backend/` and `deployments/applications/services/registry-ui/frontend/` to `applications/registry-ui/`. What stays: nothing: Terraform reads no file from this folder, so it goes away.

The `rebuild_registry_ui_backend` and `rebuild_registry_ui_frontend` recipes move from `deployments/applications/justfile` into `new:applications/registry-ui/justfile`, which also gets a `show` recipe printing the image tags it reads from `deployments/applications/services.tf`.

Every reference to the old paths is updated: `.okf/components/registry-ui.md`, `docs/how-to/rebuild-the-registry-ui-images.md`, `docs/reference/registry-ui.md`, `docs/explanation/registry-ui-cost.md`. Text inside a
heredoc or a jobspec is not edited (`.claude/rules/terraform-file-layout.md`),
so no Nomad job changes and nothing is applied. `git mv` keeps history.
The app gets a README in the shape of `applications/ov-sync-consumer/README.md`
(what it is, its recipes, where it runs) when it has none.

Outcome: `uv run --directory applications/registry-ui/backend pytest -q` passes, and `just --justfile applications/registry-ui/justfile --list` shows the build recipes, `scripts/tf_validate.sh` passes, and
`git grep 'services/registry-ui/'` finds only files that stayed and text inside
heredocs or jobspecs.

## Problems

- P1: registry-ui's application code lives under deployments/applications/services/ instead of applications/registry-ui/, without a README and justfile of its own.

## Goals

- G1: Each app's code, build and docs live in one folder under applications/, apart from what Terraform deploys.

## Outcomes

### O1: registry-ui's code builds and tests from applications/registry-ui/ and no reference points at the old path
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/registry-ui/backend/`, `deployments/applications/services/registry-ui/frontend/`, `new:applications/registry-ui/justfile`, `new:applications/registry-ui/README.md`, `deployments/applications/justfile`
- checked by: `uv run --directory applications/registry-ui/backend pytest -q` passes, and `just --justfile applications/registry-ui/justfile --list` shows the build recipes
- seen by: operator

## Could invalidate this plan

- none
