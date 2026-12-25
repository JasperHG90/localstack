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
(operator, 2026-12-25). One command builds the images from the Dockerfile that
a node's images come from, for this machine's architecture, and starts them
with their sandbox on. By default they talk to a fakes program that plays
OpenObserve, GitHub and the model, so it needs no credential and can run in
the gates. Live mode uses the real model, the real logs and the public
repository, with GitHub writes off.

In a dry run the maintainer prints each issue and pull request in full: title,
body and changed files. Today it drops them.

The addresses of GitHub's API and archives become settings, because the images
must reach the fakes. The GitHub token is sent to the API address, so the
maintainer accepts another address only when DRY_RUN is set, and the proxy's
host list still applies.

It works when one command starts the system, a question typed on the command
line gets an answer, and an update check prints what it would file. The
orchestrator joins this setup in its own ticket.

## Problems

- P1: There is no way to run the agents and ask them something without deploying them.

## Goals

- G1: The operator can judge the agents on their own machine before deploying them.

## Outcomes

### O1: One command starts the sandboxed images against fakes, a question gets an answer, and an update check prints what it would file
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/cluster-maintainer/justfile`, `new:applications/cluster-maintainer/compose.yaml`, `new:applications/cluster-maintainer/cmd/fakes/main.go`, `new:applications/cluster-maintainer/internal/maintainer/repo.go`, `new:applications/cluster-maintainer/internal/maintainer/handler.go`
- checked by: an end-to-end run that asks a question and starts an update check
- seen by: operator

### O2: The same command in live mode uses real services and files nothing
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:applications/cluster-maintainer/justfile`, `new:applications/cluster-maintainer/compose.yaml`
- checked by: a test that live mode always sets DRY_RUN, and a run by the operator
- seen by: operator

## Could invalidate this plan

- none

A riscv64 image cannot run here: this machine's emulation has neither Landlock
nor seccomp filters, so a program that needs both refuses to start. What runs
locally is the same source and Dockerfile on arm64 or amd64, and the riscv64
image gets its first run on the board, in the deploy ticket.
