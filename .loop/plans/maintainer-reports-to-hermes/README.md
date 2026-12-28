---
type: plan
title: 'Plan: maintainer-reports-to-hermes'
description: "The operator gets a report of every maintainer run through Hermes on Telegram, and the run shows in the metrics and under its own name in OpenObserve."
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-28T08:10:12+00:00'
slug: maintainer-reports-to-hermes
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# maintainer-reports-to-hermes

Relayed from: none

## Intent

The maintainer did its weekly check on 2026-12-28 at 06:00 UTC, and the operator could not
tell. Its result went to a Docker log on the board, which nothing ships. No metric counts a
scheduled check. Its model calls are in OpenObserve, but under `localstack-maintainer/...`
while everything else calls it `cluster-maintainer`. Hermes, asked whether it ran, needed 13
minutes and 8 questions to the diagnostician, and never learned the result.

After every piece of work of the maintainer, scheduled or asked for, the orchestrator sends
Hermes a report: what ran, when, how it ended, and what was filed. Hermes puts it on the
operator's Telegram and in that chat's history, so the operator can ask Hermes about it.

The report goes to Hermes's webhook, which delivers a message and runs no model
(spike:maintainer-reports-to-hermes/1). A grant on Hermes's A2A route would give the board
Hermes's tools and the operator's memory. The request is signed with a secret that only the
orchestrator and Hermes hold. agentgateway passes on that one path.

The text lands in the chat with the operator's authority, and a release note can steer what
the maintainer's model writes. So the report holds only what code wrote: the times, the end
state, and per item its kind, its link, and for an update the component and both versions.
Titles and texts of the model stay out. ADR 0069 holds: the maintainer does not call Hermes,
the orchestrator holds neither credential, and Hermes still cannot start work.

The board runs the maintainer dry (`DRY_RUN`), and this ticket leaves that to the operator.
A dry report says that nothing was filed and lists what would have been. An issue then has no
link, so `file_issue` takes the name of the component it is about, which code checks against
`components.yaml`. An issue about something else shows as "an issue".

A scheduled check that does not start, because the maintainer is off, busy or out of reach,
is reported and counted too, in fixed words and without the error's text.

A report that Hermes does not take is sent again for an hour. Hermes remembers the id of a
request for an hour, also when the delivery failed, and answers a repeat with 200 and
`duplicate`. So after an answer other than 200 the next try carries a new id. After no answer
it carries the same id, because Hermes may have delivered it. A report that is not delivered
within the hour is logged and counted as lost.

An orchestrator that restarts during a check forgets it, as today, and sends no report. That
happens on a deploy or a crash. The board's playbook restarts all programs together, which
ends the check as well.

The orchestrator counts the maintainer's work by how it ended, so the diagnostician can
answer whether it ran. The board's logs stay on the board, for the reason
`.okf/nodes/orange-pi-rv2.md` gives: the diagnostician would read words that a release note
can steer.

It works when the operator gets a report on Telegram after a check, without asking.

## Problems

- P1: Nobody is told that the maintainer worked, or what came of it.
- P2: No metric says whether a check ran or how it ended.
- P3: The maintainer's conversations carry another name in OpenObserve than its calls do.

## Goals

- G1: The operator knows of every run of the maintainer and its result without looking for it.

## Outcomes

### O1: After each piece of work the operator gets a report on Telegram, and Hermes knows it
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/orchestrator/orchestrator.go`, `applications/cluster-maintainer/internal/orchestrator/handler.go`, `applications/cluster-maintainer/internal/orchestrator/orchestrator_test.go`, `new:applications/cluster-maintainer/internal/orchestrator/report.go`, `applications/cluster-maintainer/internal/maintainer/maintainer.go`, `applications/cluster-maintainer/internal/maintainer/maintainer_test.go`, `applications/cluster-maintainer/internal/maintainer/task.go`, `applications/cluster-maintainer/internal/maintainer/task_test.go`, `applications/cluster-maintainer/compose.yaml`, `applications/cluster-maintainer/compose.live.yaml`, `applications/cluster-maintainer/compose.board.yaml`, `applications/cluster-maintainer/README.md`, `applications/cluster-maintainer/justfile`, `applications/cluster-maintainer/images_test.py`, `applications/cluster-maintainer/local_test.py`, `applications/cluster-maintainer/cmd/fakes/main.go`, `applications/cluster-maintainer/cmd/fakes/world.go`, `deployments/applications/secrets.tf`, `deployments/applications/services.tf`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/agentgateway/gateway.yaml`, `new:cli/tests/test_maintainer_report.py`, `cli/tests/test_agentgateway.py`, `.okf/components/hermes.md`, `.okf/components/agentgateway.md`, `.okf/nodes/orange-pi-rv2.md`, `docs/reference/llm-gateway.md`
- checked by: tests of the orchestrator against a made-up maintainer and webhook, and a report on Telegram after the deploy
- seen by: operator

### O2: The metrics say how many pieces of maintainer work ended, and how
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `applications/cluster-maintainer/internal/server/metrics.go`, `applications/cluster-maintainer/internal/server/server.go`, `applications/cluster-maintainer/internal/orchestrator/orchestrator.go`, `deployments/infrastructure/services/prometheus/prometheus.yml`
- checked by: a test that reads the orchestrator's metrics after a check
- seen by: operator

### O3: The maintainer's conversations start with cluster-maintainer
- kind: support
- goal: G1
- fixes: P3
- needs: none
- touches: `applications/cluster-maintainer/internal/maintainer/handler.go`, `applications/cluster-maintainer/internal/server/server.go`, `applications/cluster-maintainer/internal/maintainer/handler_test.go`
- checked by: a test of the session that the maintainer's model calls carry
- seen by: operator

## Could invalidate this plan

- Hermes's webhook does not deliver to Telegram and to the chat's history without running a model, or takes an unsigned request. Settled by spike:maintainer-reports-to-hermes/1.
