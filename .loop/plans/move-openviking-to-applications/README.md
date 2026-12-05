---
type: plan
title: 'Plan: move-openviking-to-applications'
description: Move openviking's application code from deployments/applications/services/openviking/ to applications/openviking/ with its own README and justfile, leaving the files Terraform reads beside the jobspec.
slug: move-openviking-to-applications
epic: apps-to-applications
depends_on: [move-dash-to-applications]
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T20:32:48+00:00'
---

# move-openviking-to-applications

Relayed from: none

## Intent

Application code sits under `deployments/applications/services/`, mixed with
the jobspecs. The operator wants it under `applications/<app>/`, the way
`applications/ov-sync-consumer/` is, each app with its own README and
justfile. The jobspecs and every file Terraform reads at apply time stay in
`deployments/applications/services/` (operator, 2026-12-05).

This ticket moves `deployments/applications/services/openviking/` image build (Dockerfile.openviking, keep-paid-results.patch, justfile, README) to `applications/openviking/`. What stays: `ov.conf.json`, which `deployments/applications/services.tf` reads through `templatefile()` and `scripts/check_openviking_config.py` checks.

Its justfile's `dotenv-filename` and services.tf tag lookup get new relative paths. The tests stay in `cli/tests/`: `cli/tests/test_openviking_version.py`, `cli/tests/test_openviking_keep_paid_results.py` and the README path in `cli/tests/test_ov_fresh_instance.py` point at `applications/openviking/`; the `ov.conf.json` paths in `cli/tests/test_ov_fresh_instance.py` and `cli/tests/test_restore_s3.py` stay.

Every reference to the old paths is updated: `.okf/components/openviking-service.md`, `.okf/components/openviking-database.md`, `.okf/components/ov-dash.md`, `.okf/practices/openviking-vision-models.md`, `docs/reference/openviking.md`, `docs/explanation/openviking-identity.md`, comments in `deployments/applications/services.tf` and `deployments/infrastructure/oidc.tf` outside heredocs, and `scripts/check_openviking_config.py`'s README mention; `.okf/proposals/openviking-dashboard.md`, and accepted decision record 0021 gets a dated Corrections line where a moved path appears. Text inside a
heredoc or a jobspec is not edited (`.claude/rules/terraform-file-layout.md`),
so no Nomad job changes and nothing is applied. `git mv` keeps history.
The app gets a README in the shape of `applications/ov-sync-consumer/README.md`
(what it is, its recipes, where it runs) when it has none.

Outcome: `just --justfile applications/openviking/justfile` prints both tags from `deployments/applications/services.tf`, every `COPY` source exists under `applications/openviking/`, and the `openviking-config` prek hook still passes, `scripts/tf_validate.sh` passes, and
`git grep 'services/openviking/'` finds only files that stayed and text inside
heredocs or jobspecs.

## Problems

- P1: openviking's application code lives under deployments/applications/services/ instead of applications/openviking/, without a README and justfile of its own.

## Goals

- G1: Each app's code, build and docs live in one folder under applications/, apart from what Terraform deploys.

## Outcomes

### O1: openviking's code builds and tests from applications/openviking/ and no reference points at the old path
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/openviking/`, `applications/openviking/`, `cli/tests/test_openviking_version.py`, `cli/tests/test_openviking_keep_paid_results.py`, `cli/tests/test_ov_fresh_instance.py`, `deployments/applications/services.tf`, `deployments/infrastructure/oidc.tf`
- checked by: `just --justfile applications/openviking/justfile` prints both tags from `deployments/applications/services.tf`, every `COPY` source exists under `applications/openviking/`, and the `openviking-config` prek hook still passes
- seen by: operator

## Could invalidate this plan

- none
