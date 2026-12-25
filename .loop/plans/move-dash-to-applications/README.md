---
type: plan
title: 'Plan: move-dash-to-applications'
description: Move dash's application code from deployments/applications/services/dash/ to applications/dash/ with its own README and justfile, leaving the files Terraform reads beside the jobspec.
slug: move-dash-to-applications
epic: apps-to-applications
depends_on: []
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T20:31:25+00:00'
---

# move-dash-to-applications

Relayed from: none

## Intent

Application code sits under `deployments/applications/services/`, mixed with
the jobspecs. The operator wants it under `applications/<app>/`, the way
`applications/ov-sync-consumer/` is, each app with its own README and
justfile. The jobspecs and every file Terraform reads at apply time stay in
`deployments/applications/services/` (operator, 2026-12-05).

This ticket moves `deployments/applications/services/dash/backend/` and `deployments/applications/services/dash/frontend/` to `applications/dash/backend/` and `applications/dash/frontend/`. What stays: `deployments/applications/services/dash/tiles.json`, which `nomad_job.dash` reads through `file()` in `deployments/applications/services.tf`.

The backend test `test_tiles.py` reads the shipped `tiles.json` by a path relative to itself; it must point at its new home under `deployments/`. The `rebuild_dash_backend` and `rebuild_dash_frontend` recipes move from `deployments/applications/justfile` into `new:applications/dash/justfile`, which also gets a `show` recipe printing the image tags it reads from `deployments/applications/services.tf`. This ticket also records the layout as a draft decision record under `.okf/decisions/` (application code in `applications/<app>/`, jobspecs and the files Terraform reads beside them in `deployments/`), and updates the Layout table of `README.md`. The other six moves depend on this ticket, so the record lands before any of them.

Every reference to the old paths is updated: `.okf/components/dash.md`, `docs/how-to/rebuild-the-dash-images.md`, `docs/how-to/change-a-dash-tile.md`, `docs/reference/dash.md`, `docs/explanation/dash-routing.md`, `.okf/nodes/ubuntu.md`, `.okf/proposals/openviking-dashboard.md`. Text inside a
heredoc or a jobspec is not edited (`.claude/rules/terraform-file-layout.md`),
so no Nomad job changes and nothing is applied. `git mv` keeps history.
The app gets a README in the shape of `applications/ov-sync-consumer/README.md`
(what it is, its recipes, where it runs) when it has none.

Outcome: `uv run --directory applications/dash/backend pytest -q` passes, and `just --justfile applications/dash/justfile --list` shows the build recipes, `scripts/tf_validate.sh` passes, and
`git grep 'services/dash/'` finds only files that stayed and text inside
heredocs or jobspecs.

## Problems

- P1: dash's application code lives under deployments/applications/services/ instead of applications/dash/, without a README and justfile of its own.

## Goals

- G1: Each app's code, build and docs live in one folder under applications/, apart from what Terraform deploys.

## Outcomes

### O1: dash's code builds and tests from applications/dash/ and no reference points at the old path
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/dash/backend/`, `deployments/applications/services/dash/frontend/`, `new:applications/dash/justfile`, `new:applications/dash/README.md`, `deployments/applications/justfile`, `README.md`
- checked by: `uv run --directory applications/dash/backend pytest -q` passes, and `just --justfile applications/dash/justfile --list` shows the build recipes
- seen by: operator

### O2: A draft decision record and the README Layout table describe the new layout
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `.okf/decisions/`, `README.md`
- checked by: `kmctl check` passes and `README.md`'s Layout table names `applications/` for app code
- seen by: operator

## Could invalidate this plan

- none
