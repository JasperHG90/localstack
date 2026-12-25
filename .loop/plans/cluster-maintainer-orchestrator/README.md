---
type: plan
title: 'Plan: cluster-maintainer-orchestrator'
description: Add an orchestrator agent that is the single entry point for the diagnostician and the repository maintainer.
slug: cluster-maintainer-orchestrator
schema_version: '2.0'
epic: cluster-maintainer
depends_on:
- cluster-maintainer-split
- cluster-maintainer-local-run
- cluster-maintainer-write-limits
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:04:51+00:00'
---

# cluster-maintainer-orchestrator

## Intent

An orchestrator agent, as a third program that the diagnostician and the
maintainer both report to (operator, 2026-12-25). The operator asks it anything.
It asks the diagnostician why something is wrong, and it asks the maintainer to
look for updates or to propose one. It also starts the update check on a schedule.

It is a sandboxed image like the other two, with a proxy of its own that passes
only the two agents and agentgateway. It holds no GitHub token and no OpenObserve
login, and refuses to start when it finds one.

It reads text that came from private logs, so nothing it writes may reach a
public page. The maintainer enforces that itself: from the caller `orchestrator`
it accepts only a task (`check` or `update`), a component that `components.yaml`
names, and a version made of digits and dots. Any other text is refused before a
model sees it. In the other direction the maintainer answers with a status and the
links of what it filed, never with text from a release note, which is untrusted.

An update check takes up to 45 minutes, and a call to an agent ends after 8. So
the orchestrator starts the task and asks for its result later, and the maintainer
gets 45 minutes for a task from the orchestrator. The schedule is a weekday and an
hour, so a restart neither skips nor repeats a check, and it needs no model.

Hermes does not call the orchestrator, which refuses it. It asks the diagnostician
directly, as it can today, so a question from Hermes never reaches a program that
can start public work. What Hermes gets back is the ticket
`cluster-maintainer-hermes-answer`.

The local run and the C4 diagrams in the README gain the third program.

It works when a question to the orchestrator gets a diagnosis, when an update check
starts at its hour, and when a test shows that free text cannot reach the
maintainer.

## Problems

- P1: The operator has to know which agent to ask, and carry a finding from one to the other.
- P2: Nothing starts an update check.

## Goals

- G1: The operator has one agent to talk to, and private log text still cannot reach a public page.

## Outcomes

### O1: The operator asks one agent, which gets a diagnosis or a proposed update from the other two through fixed fields
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/cluster-maintainer/cmd/orchestrator/main.go`, `new:applications/cluster-maintainer/internal/orchestrator/orchestrator.go`, `applications/cluster-maintainer/internal/maintainer/handler.go`, `applications/cluster-maintainer/internal/server/server.go`, `applications/cluster-maintainer/compose.yaml`, `applications/cluster-maintainer/Dockerfile`, `applications/cluster-maintainer/README.md`
- checked by: tests at the maintainer's door with free text, and the local run with all three programs
- seen by: operator

### O2: An update check starts at its weekday and hour
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `new:applications/cluster-maintainer/internal/orchestrator/schedule.go`
- checked by: a test with a clock that it controls
- seen by: operator

## Could invalidate this plan

- An A2A task may stop when the call that started it ends. Then a check of 45 minutes cannot be started and asked for later. Settled by spike:cluster-maintainer-orchestrator/1: the task runs on and its answer can be fetched. A restart of the maintainer still loses a running check, and the next one is a week later or when the operator asks.
