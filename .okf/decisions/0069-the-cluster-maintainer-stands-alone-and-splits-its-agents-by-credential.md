---
type: decision
title: "ADR 0069: The cluster maintainer stands alone and splits its agents by credential"
description: "The agent that reads private logs and the one that writes to public GitHub are separate programs, coordinated by an orchestrator of their own and not by Hermes."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-25T12:26:19Z
status: stable
sources:
  - resource: "applications/cluster-maintainer"
related:
  - /decisions/0066-hermes-runs-the-model-s-commands-in-a-separate-gvisor-job.md
verified:
  - by: human:JasperHG90
    at: 2026-12-25T20:46:07Z
---

# ADR 0069: The cluster maintainer stands alone and splits its agents by credential

## Context

A prototype in pull request 23 has two agents. One finds out why something on
the cluster is unhealthy, from logs and metrics. The other keeps this
repository up to date with issues and draft pull requests. The logs are
private and the repository is public. The prototype ran both in one process,
which held the log login and the GitHub token. The second agent could also ask
Hermes, and Hermes could ask the first.

### Who this affects

The operator, who runs the agents and merges what they propose. Hermes, as a
caller. Anyone who adds an agent to the cluster maintainer.

## Decision

The cluster maintainer is a system of its own, and Hermes does not run it. The
agent that reads logs and the agent that publishes are separate programs with
separate credentials. An orchestrator, which is not built yet, will be a third
program that both report to.

Release notes from the internet can carry instructions for a model. A program
that reads them must have no path to private logs, so that a tricked model has
nothing to leak.

One process with two sets of tools keeps the sides apart only in code. Hermes
as orchestrator would join both sides in an agent that has a GitHub token and
the operator's memory. No orchestrator would leave the operator to carry each
finding across.

- A program **MUST NOT** hold both a log credential and a credential that can
  publish, and **MUST** refuse to start when it finds the other's.
- The maintainer **MUST NOT** call Hermes or the diagnostician, and **MUST**
  refuse Hermes as a caller.
- Hermes **MAY** ask for a diagnosis.
- The orchestrator **MUST NOT** hold either credential, and **MUST** send the
  maintainer fixed fields only, never free text.

## Consequences

### What becomes easier

- Each program gets its own user, network rules and token.
- The system works while Hermes is down.
- The maintainer needs no Grafeo library, so it builds without C.

### What becomes harder

- There are two programs to run now, and three with the orchestrator.
- The maintainer cannot ask what the operator prefers. It files an issue
  instead.
- The maintainer forgets its conversations when it stops.

### Risks we accept

- The orchestrator will read text that came from private logs, so the fixed
  fields are what keeps that text out of public issues.

## Revisit when

- The repository becomes private.
- Hermes no longer holds a token that can publish.

## Corrections

- 2026-12-25: The orchestrator is built, as `cmd/orchestrator` of
  `applications/cluster-maintainer`. There are three programs to run.
