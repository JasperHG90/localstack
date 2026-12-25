---
type: plan
title: 'Plan: cluster-maintainer-split'
description: Move the two agents of PR 23 into applications/ as two programs that share no credential and never call Hermes.
slug: cluster-maintainer-split
schema_version: '2.0'
epic: cluster-maintainer
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:03:54+00:00'
---

# cluster-maintainer-split

## Intent

The cluster maintainer is a standalone system: a diagnostician that reads
private logs, a repository maintainer that writes to public GitHub, and later
an orchestrator of its own. Hermes does not orchestrate it (operator,
2026-12-25). Hermes may ask for a diagnosis, as an ordinary caller, and
nothing else.

Pull request 23 has both agents in one process, at commit be787ae8 of the
branch cluster-agent. That process holds the OpenObserve login and the GitHub
token, and the maintainer can ask Hermes, which can ask the diagnostician.
This ticket ports that code to `new:applications/cluster-maintainer/go.mod`
and its siblings as two programs. The pull request itself is left alone.

It works when each program starts with only its own settings, the maintainer
has no tool that calls Hermes, and the Go checks run in pre-commit.
Deployment, the orchestrator and tighter write limits are other tickets.

The hook cannot compile the Grafeo memory code, which needs a C library built
separately. Its two tests keep running through a just recipe, as they do in the
pull request.

## Problems

- P1: One process holds both the OpenObserve login and the GitHub token, so only code keeps private logs away from the public repository.
- P2: The maintainer can ask Hermes, and Hermes can ask the diagnostician, which opens a path from private logs to a public issue.

## Goals

- G1: Nothing that can publish can reach the logs, directly or through another agent.

## Outcomes

### O1: The diagnostician and the maintainer are two programs, each refusing to start with the other's credential set
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/cluster-maintainer/cmd/diagnostician/main.go`, `new:applications/cluster-maintainer/cmd/maintainer/main.go`
- checked by: tests that start each program's settings with its own variables, and with the other's credential added
- seen by: operator

### O2: The maintainer has no tool or setting that reaches Hermes
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `new:applications/cluster-maintainer/internal/maintainer/maintainer.go`
- checked by: a test on the maintainer's exact list of tool names
- seen by: operator

### O3: Hermes can call the diagnostician and is refused by the maintainer
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `new:applications/cluster-maintainer/internal/server/server.go`
- checked by: a test that sends a valid Hermes token to both programs
- seen by: calling code

### O4: Pre-commit runs gofmt, go vet and the Go tests of the new module
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.pre-commit-config.yaml`
- checked by: the hook failing on a broken Go test
- seen by: operator

## Could invalidate this plan

- The module of pull request 23 does not build and pass its tests in the Go environment that the pre-commit hooks use, so the gates could not cover it. Settled by spike:cluster-maintainer-split/1: gofmt, vet and the tests pass on the hooks' own Go 1.27.4, with and without cgo.
