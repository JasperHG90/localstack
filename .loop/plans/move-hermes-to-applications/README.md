---
type: plan
title: 'Plan: move-hermes-to-applications'
description: Move hermes's application code from deployments/applications/services/hermes/ to applications/hermes/ with its own README and justfile, leaving the files Terraform reads beside the jobspec.
slug: move-hermes-to-applications
epic: apps-to-applications
depends_on: [move-dash-to-applications]
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T20:32:19+00:00'
---

# move-hermes-to-applications

Relayed from: none

## Intent

Application code sits under `deployments/applications/services/`, mixed with
the jobspecs. The operator wants it under `applications/<app>/`, the way
`applications/ov-sync-consumer/` is, each app with its own README and
justfile. The jobspecs and every file Terraform reads at apply time stay in
`deployments/applications/services/` (operator, 2026-12-05).

This ticket moves `deployments/applications/services/hermes/Dockerfile` and `openviking_tools/`, the plugin the image builds in, to `applications/hermes/`. What stays: `SOUL.md`, `skills/` and `ov_auth_proxy.py`, which `nomad_job.hermes` reads through `file()` and `fileset()`, and any other file the jobspec or Terraform reads.

The `rebuild_hermes` recipe moves from `deployments/applications/justfile` into `new:applications/hermes/justfile`, building from the new folder, with a `show` recipe printing the image tag. `register-cron.sh`, a hand-run script no Terraform file reads, moves too. The tests stay in `cli/tests/`: `cli/tests/test_hermes_version.py`, `cli/tests/test_hermes_openviking_tools.py` and `cli/tests/test_hermes_save_skill.py` build their paths from `Path` pieces, so each gets one constant for the moved build folder and one for the staying `SOUL.md` and `skills/`. Mentions of `just rebuild_hermes` in `.okf/components/hermes.md`, decision 0019 (a Corrections line), and comments in `deployments/applications/justfile` and embark's justfile change to the new recipe.

Every reference to the old paths is updated: `.okf/components/hermes.md`, `docs/how-to/save-something-to-openviking-through-hermes.md`; accepted decision records 0019, 0020 and 0023 keep their text and get a dated line under `## Corrections` where a path moved. Text inside a
heredoc or a jobspec is not edited (`.claude/rules/terraform-file-layout.md`),
so no Nomad job changes and nothing is applied. `git mv` keeps history.
The app gets a README in the shape of `applications/ov-sync-consumer/README.md`
(what it is, its recipes, where it runs) when it has none.

Outcome: `docker build` context check: `just --justfile applications/hermes/justfile --list` shows the build recipe, and every `COPY` source in the moved Dockerfile exists under `applications/hermes/`, `scripts/tf_validate.sh` passes, and
`git grep 'services/hermes/'` finds only files that stayed and text inside
heredocs or jobspecs.

## Problems

- P1: hermes's application code lives under deployments/applications/services/ instead of applications/hermes/, without a README and justfile of its own.

## Goals

- G1: Each app's code, build and docs live in one folder under applications/, apart from what Terraform deploys.

## Outcomes

### O1: hermes's code builds and tests from applications/hermes/ and no reference points at the old path
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `cli/tests/test_hermes_version.py`, `cli/tests/test_hermes_openviking_tools.py`, `cli/tests/test_hermes_save_skill.py`, `deployments/applications/services/hermes/register-cron.sh`, `deployments/applications/services/hermes/Dockerfile`, `deployments/applications/services/hermes/openviking_tools/`, `new:applications/hermes/justfile`, `new:applications/hermes/README.md`, `deployments/applications/justfile`
- checked by: `docker build` context check: `just --justfile applications/hermes/justfile --list` shows the build recipe, and every `COPY` source in the moved Dockerfile exists under `applications/hermes/`
- seen by: operator

## Could invalidate this plan

- none
