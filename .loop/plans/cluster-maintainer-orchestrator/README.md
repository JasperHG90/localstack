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
it accepts only a task (`check` or `update`), and for `update` a component that
`components.yaml` names. There is no version field, because an address such as
10.0.0.5 looks like one: `update` always means the newest release. Any other text
is refused before a model sees it.

In the other direction the maintainer's code, not its model, builds the answer: a
status, and the addresses that GitHub returned for what was filed. A dry run
answers with the number of items it would have filed, and prints them in the
maintainer's own log. The words of the maintainer's model stay in that log, since
a release note can steer them.

An update check takes up to 45 minutes, and a call to an agent ends after 8. So
the orchestrator starts the task and asks for its result later, keeping the ids of
running tasks in memory, and the maintainer gets 45 minutes for a task from the
orchestrator. The time a diagnosis may take inside a question is shorter than the
question's own limit, so that the orchestrator can still answer when it is slow.

The schedule is a weekday and an hour in UTC, and needs no model. The program
stores nothing: if it is down at that hour, the check is skipped until the next
week, and it never runs twice for the same hour unless the program restarts within
that minute.

Hermes does not call the orchestrator, which refuses it. It asks the diagnostician
directly, as it can today, so a question from Hermes never reaches a program that
can start public work. What Hermes gets back is the ticket
`cluster-maintainer-hermes-answer`.

The local run and the C4 diagrams in the README gain the third program, and the
test that keeps the programs' code apart covers it.

It works when a question to the orchestrator gets a diagnosis, when an update check
starts at its hour, and when a test shows that free text cannot reach the
maintainer.

## Problems

- P1: The operator has to know which agent to ask, and carry a finding from one to the other.
- P2: Nothing starts an update check.

## Goals

- G1: The operator has one agent to talk to, and private log text still cannot reach a public page.
- G2: The repository is checked for updates without anyone asking.

## Outcomes

### O1: The operator asks one agent, which gets a diagnosis or a proposed update from the other two through fixed fields
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/cluster-maintainer/cmd/orchestrator/main.go`, `new:applications/cluster-maintainer/internal/orchestrator/orchestrator.go`, `applications/cluster-maintainer/internal/maintainer/handler.go`, `applications/cluster-maintainer/internal/maintainer/maintainer.go`, `applications/cluster-maintainer/internal/server/server.go`, `applications/cluster-maintainer/compose.yaml`, `applications/cluster-maintainer/compose.live.yaml`, `applications/cluster-maintainer/justfile`, `applications/cluster-maintainer/local_test.py`, `applications/cluster-maintainer/programs_test.go`, `applications/cluster-maintainer/Dockerfile`, `applications/cluster-maintainer/README.md`
- checked by: tests at the maintainer's door with free text and an IP address, a test that the answer holds nothing the model wrote, and the local run with all three programs
- seen by: operator

### O2: An update check starts at its weekday and hour
- kind: behaviour
- goal: G2
- fixes: P2
- needs: O1
- touches: `new:applications/cluster-maintainer/internal/orchestrator/schedule.go`
- checked by: a test with a clock that it controls
- seen by: operator

## Could invalidate this plan

- An A2A task may stop when the call that started it ends. Then a check of 45 minutes cannot be started and asked for later. Settled by spike:cluster-maintainer-orchestrator/1: the task runs on and its answer can be fetched. A restart of the maintainer still loses a running check, and the next one is a week later or when the operator asks.
