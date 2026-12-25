---
type: plan
title: 'Plan: move-embark-to-applications'
description: Move embark's application code from deployments/applications/services/embark/ to applications/embark/ with its own README and justfile, leaving the files Terraform reads beside the jobspec.
slug: move-embark-to-applications
epic: apps-to-applications
depends_on: [move-dash-to-applications]
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T20:33:01+00:00'
---

# move-embark-to-applications

Relayed from: none

## Intent

Application code sits under `deployments/applications/services/`, mixed with
the jobspecs. The operator wants it under `applications/<app>/`, the way
`applications/ov-sync-consumer/` is, each app with its own README and
justfile. The jobspecs and every file Terraform reads at apply time stay in
`deployments/applications/services/` (operator, 2026-12-05).

This ticket moves `deployments/applications/services/embark/` image build (Dockerfile.embark, justfile, README) to `applications/embark/`. What stays: `config.toml`, `models.json` and `pull.sh`, which `nomad_job.embark` reads through `file()`.

Its justfile's `dotenv-filename` and services.tf tag lookup get new relative paths.

Every reference to the old paths is updated: `.okf/components/embark.md`, `.okf/components/container-registry.md`, `.okf/nodes/jetson-orin-nano.md`, `docs/how-to/respond-to-a-retrieval-quality-alert.md`, the comment above `nomad_job.embark` in `deployments/applications/services.tf` that names the moved README, the "same directory" wording in `.okf/components/embark.md`, and the comment in the moved `Dockerfile.openviking` if that ticket has landed. Text inside a
heredoc or a jobspec is not edited (`.claude/rules/terraform-file-layout.md`),
so no Nomad job changes and nothing is applied. `git mv` keeps history.
The app gets a README in the shape of `applications/ov-sync-consumer/README.md`
(what it is, its recipes, where it runs) when it has none.

Outcome: `just --justfile applications/embark/justfile` prints its tag from `deployments/applications/services.tf`, and every `COPY` source exists under `applications/embark/`, `scripts/tf_validate.sh` passes, and
`git grep 'services/embark/'` finds only files that stayed and text inside
heredocs or jobspecs.

## Problems

- P1: embark's application code lives under deployments/applications/services/ instead of applications/embark/, without a README and justfile of its own.

## Goals

- G1: Each app's code, build and docs live in one folder under applications/, apart from what Terraform deploys.

## Outcomes

### O1: embark's code builds and tests from applications/embark/ and no reference points at the old path
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/embark/Dockerfile.embark`, `deployments/applications/services/embark/justfile`, `deployments/applications/services/embark/README.md`, `applications/embark/`, `deployments/applications/services.tf`
- checked by: `just --justfile applications/embark/justfile` prints its tag from `deployments/applications/services.tf`, and every `COPY` source exists under `applications/embark/`
- seen by: operator

## Could invalidate this plan

- none
