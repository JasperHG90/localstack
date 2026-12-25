---
type: plan
title: 'Plan: move-driftwatch-to-applications'
description: Move driftwatch's application code from deployments/applications/services/driftwatch/ to applications/driftwatch/ with its own README and justfile, leaving the files Terraform reads beside the jobspec.
slug: move-driftwatch-to-applications
epic: apps-to-applications
depends_on: [move-dash-to-applications]
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T20:32:06+00:00'
---

# move-driftwatch-to-applications

Relayed from: none

## Intent

Application code sits under `deployments/applications/services/`, mixed with
the jobspecs. The operator wants it under `applications/<app>/`, the way
`applications/ov-sync-consumer/` is, each app with its own README and
justfile. The jobspecs and every file Terraform reads at apply time stay in
`deployments/applications/services/` (operator, 2026-12-05).

This ticket moves `deployments/applications/services/driftwatch/` (src, tests, pyproject, lock, Dockerfile, justfile, README, `build_rerank_goldset.py`) to `applications/driftwatch/`. What stays: `goldset.jsonl` and `rerank-goldset.jsonl`, which `nomad_job.driftwatch` reads through `file()`.

Its justfile's `dotenv-filename` and the services.tf tag lookup get new relative paths. `build_rerank_goldset.py` writes the goldset that stays behind, so its output path points there. Its existing README moves and gains what the new layout needs. `deployments/applications/services/driftwatch/tests/test_goldset.py` reads both shipped goldsets through `Path(__file__).resolve().parents[1]`; it must point at their home under `deployments/`. The `#` comment above `nomad_job.driftwatch` in `deployments/applications/services.tf` (outside any heredoc) names driftwatch's README and the justfile beside it by their old folder, so it is updated to the new folder.

Every reference to the old paths is updated: `.okf/components/driftwatch.md`, `docs/how-to/reseed-the-driftwatch-baseline.md`, `docs/reference/retrieval-quality.md`, `docs/explanation/retrieval-quality-canary.md`. Text inside a
heredoc or a jobspec is not edited (`.claude/rules/terraform-file-layout.md`),
so no Nomad job changes and nothing is applied. `git mv` keeps history.
The app gets a README in the shape of `applications/ov-sync-consumer/README.md`
(what it is, its recipes, where it runs) when it has none.

Outcome: `uv run --directory applications/driftwatch pytest -q` passes, and `just --justfile applications/driftwatch/justfile show` (or its listing) prints the tag read from `deployments/applications/services.tf`, `scripts/tf_validate.sh` passes, and
`git grep 'services/driftwatch/'` finds only files that stayed and text inside
heredocs or jobspecs.

## Problems

- P1: driftwatch's application code lives under deployments/applications/services/ instead of applications/driftwatch/, without a README and justfile of its own.

## Goals

- G1: Each app's code, build and docs live in one folder under applications/, apart from what Terraform deploys.

## Outcomes

### O1: driftwatch's code builds and tests from applications/driftwatch/ and no reference points at the old path
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/driftwatch/`, `applications/driftwatch/`, `deployments/applications/services.tf`
- checked by: `uv run --directory applications/driftwatch pytest -q` passes, and `just --justfile applications/driftwatch/justfile show` (or its listing) prints the tag read from `deployments/applications/services.tf`
- seen by: operator

## Could invalidate this plan

- none
