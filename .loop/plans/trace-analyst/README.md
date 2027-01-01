---
type: plan
title: 'Plan: trace-analyst'
description: "An agent on the cluster maintainer's board reads the AI traces in OpenObserve every day and reports what it found through Hermes."
slug: trace-analyst
tags:
- plan
epic: trace-analyst
depends_on:
- remember-refusals
priority: 1
schema_version: '2.0'
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:55:57+00:00'
---

# trace-analyst

Relayed from: none

## Intent

OpenObserve holds a trace of every model call the lab's agents make, and nobody reads them unless
something breaks. The operator wants an agent dedicated to them. This ticket builds the part that
observes. `trace-analyst-evals` adds evaluations and experiments. Pull requests that improve the
agents are deferred by the operator and in neither ticket.

The operator chose the cluster maintainer's board. The agent is a fourth program there, beside the
orchestrator, the diagnostician and the maintainer, with its own proxy, gateway key, OpenObserve
login and secret for reports. It is not part of the diagnostician, whose login may not read traces
because they hold every caller's prompts. By ADR 0069 it holds no credential that can publish, and
refuses to start when it finds one.

The voice note's open questions, answered here:

- **What it reads.** OpenObserve's search API: the `default` traces stream, and `_llm_scores` for
  the scores that exist, which is a log stream and needs a grant of its own. Code builds each query with a bounded window and row count, as
  `logsSQL` does for the diagnostician, so the model picks filters and never writes SQL.
- **How it is scheduled.** By itself, once a day, with the clock loop in
  `applications/cluster-maintainer/internal/orchestrator/schedule.go`, which today knows only
  weekly times. It moves to a shared package, because `programs_test.go` keeps the programs out of
  each other's packages. The operator can also ask it a question over A2A through agentgateway.
- **Where its report goes.** To Telegram, through a webhook route of Hermes with a secret of its
  own that Hermes does not remember, for the reasons in ADR 0077: a trace can steer what the model
  writes. The route also needs its exact path in the gateway's configuration, beside the two that
  are there. Code sends the report, and the filter for secrets and copied text applies.

**Memory.** The operator asked for the same embedded graph database the diagnostician has, Grafeo. The
analyst gets `recall` and `remember` on a graph of its own, in its own folder: one file cannot serve
two programs, and what the diagnostician learned from private logs stays there (ADR 0069). It
remembers what is normal for an agent, tool or model, causes it confirmed, and which improvements
the operator took or refused, so that a report does not repeat itself. `Memory` moves from
`applications/cluster-maintainer/internal/diagnostician/memory.go` to a package both programs may
import, as `internal/report` did. Each program says which kinds of thing a fact may be about:
`job:` and `node:` there, `agent:`, `tool:` and `model:` here, checked against the traces. The
fixes of `remember-refusals` land first, so the analyst does not inherit those faults.

Hermes does not remember the report, and a reply on Telegram goes to Hermes, so neither can tell the
analyst anything. Code therefore keeps the last 14 reports it sent in the memory folder. The next
day's digest holds their findings, with an instruction to report one again only when its numbers
changed, and a conversation over A2A starts with the latest report. The operator says there which
improvement they took or refused, and the agent saves that with `remember`.

**What the model gets.** A digest made by code, not the calls: one day's input messages add up to
about 470 million characters (spike:trace-analyst/1). The digest holds counts per caller, model and
tool for today and yesterday, the largest sessions, repeated tool calls, failed calls and a few short
samples of tool errors. A trial digest of 40,000 characters gave a report in 16 seconds. The model
miscounted when it had to add up rows itself (spike:trace-analyst/2). So code does every count, and
checks that each trace id in the report is in the digest.

A report names failing calls, slow or costly sessions, repeated tool errors and changes since the
day before, each with counts and a trace id, and never quotes a prompt.

A trace can hold a secret as the caller sent it, because the gateway masks only what the model
gets. The program's own masking is the only protection here. The flag `gateway_masked` cannot help:
the tool-call rows the samples come from do not carry it, and on model calls it stays set for the
rest of a session that once held a secret, so leaving those rows out would drop whole sessions from
the counts. So every text column is masked in code before the model sees it, with the same pattern
the gateway uses in `deployments/applications/services/agentgateway/gateway.yaml`. `internal/secrets`
knows fewer formats and only detects. A test compares the two patterns and fails when they differ.
The digest counts masked calls. The agent's own calls are left out of what it reads, or it would
report on itself.

**Which model reads the traces.** `ollama/deepseek-v4.1-flash`, as the board's other agents use. On
2026-12-31 the operator allowed trace text to go there, after being told that traces hold every
caller's private prompts and that masking catches only known secret formats. The same holds for
`trace-analyst-evals`.

It works when a report arrives on Telegram without anyone asking, and each trace id in it opens a
trace that shows what the report says.

## Problems

- P1: Failures, waste and drift in the agents' model calls stay unseen until someone opens OpenObserve and looks.

## Goals

- G1: The operator learns each day what the AI traces show, without opening OpenObserve.

## Outcomes

### O1: A daily report on the AI traces reaches the operator's Telegram, the operator can ask the agent about them, and it remembers what it learned and reported
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/cluster-maintainer/cmd/analyst/main.go`, `applications/cluster-maintainer/internal/diagnostician/memory.go`, `new:applications/cluster-maintainer/internal/analyst/tools.go`, `applications/cluster-maintainer/compose.board.yaml`, `applications/cluster-maintainer/programs_test.go`, `bootstrap/playbooks/configure_cluster_maintainer.yml`, `deployments/applications/secrets.tf`, `deployments/applications/services.tf`, `deployments/applications/variables.tf`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/agentgateway/gateway.yaml`, `applications/cluster-maintainer/internal/orchestrator/schedule.go`, `applications/cluster-maintainer/Dockerfile`, `applications/cluster-maintainer/compose.yaml`, `applications/cluster-maintainer/compose.live.yaml`
- checked by: Go tests on the queries, the masking, the schedule, the memory and the report; after the deploy, one scheduled report on Telegram whose trace ids open in OpenObserve
- seen by: operator

### O2: A decision record says why the trace reader is a program of its own, and the docs and diagrams show it
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:.okf/decisions/0086-the-trace-analyst-is-a-program-of-its-own.md`, `.okf/decisions/index.md`, `applications/cluster-maintainer/README.md`, `.okf/nodes/orange-pi-rv2.md`, `.okf/architecture/cluster-c4.md`, `docs/how-to/ask-the-cluster-maintainer.md`, `docs/reference/llm-gateway.md`
- checked by: `kmctl check` and `just pre_commit`
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve runs on a small node, and a day of traces may be too much to query. Settled by spike:trace-analyst/1: the slowest daily query took under 2 seconds.
- R2: The model may find nothing useful in what fits in its context. Settled by spike:trace-analyst/2: the operator read a trial report on one real day and wants to build on it.
- R3: The report's model runs at an outside provider, so text of private prompts from every caller leaves the house again, in one place.
