---
type: plan
title: 'Plan: cluster-maintainer-local-run'
description: Run the whole cluster maintainer on the operator machine from the deployable images, first against fakes and then against real services in dry run.
slug: cluster-maintainer-local-run
schema_version: '2.0'
epic: cluster-maintainer
depends_on:
- cluster-maintainer-sandbox
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:08:33+00:00'
---

# cluster-maintainer-local-run

## Intent

The operator can test and run the system before anything is deployed
(operator, 2026-12-25). One command starts the same sandboxed images that a
node would run. By default they talk to fakes of OpenObserve, GitHub and the
model, so it needs no credential and can run in the gates. A second mode uses
the real model, the real logs and the public repository, with GitHub writes
off.

It works when one command starts the system, a question typed on the command
line gets an answer, and an update check shows what it would file without
filing it. The orchestrator joins this setup in its own ticket.

## Problems

- P1: There is no way to run the agents and ask them something without deploying them.

## Goals

- G1: The operator can judge the agents on their own machine before deploying them.

## Outcomes

### O1: One command starts the sandboxed images against fakes, and a question gets an answer
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/cluster-maintainer/justfile`, `new:applications/cluster-maintainer/compose.yaml`
- checked by: an end-to-end run that asks a question and starts an update check
- seen by: operator

### O2: The same command in live mode uses real services and prints the issues and pull requests it would file
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:applications/cluster-maintainer/justfile`
- checked by: a test that live mode always sets DRY_RUN, and a run by the operator
- seen by: operator

## Could invalidate this plan

- none
