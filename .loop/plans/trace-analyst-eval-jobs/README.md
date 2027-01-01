---
type: plan
title: 'Plan: trace-analyst-eval-jobs'
description: "The trace analyst rewrites, starts and pauses eval jobs in OpenObserve that score new spans of the lab's agents."
slug: trace-analyst-eval-jobs
tags:
- plan
epic: trace-analyst
depends_on:
- trace-analyst-evals
priority: 3
status: draft
schema_version: '2.0'
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T14:49:52+00:00'
---

# trace-analyst-eval-jobs

Relayed from: none

## Intent

The operator asked that the trace analyst can also make eval jobs. An eval job scores new spans until
someone stops it, so it keeps costing after the agent is done. Split from `trace-analyst-evals` after
its plan review.

- **Three job slots.** A job the agent makes itself cannot be started until root grants its id
  (spike:trace-analyst-evals/3). So the apply makes three draft jobs once and grants each to the
  agent, which rewrites, starts and pauses them. They are not files in
  `deployments/applications/openobserve/evals/`, because the push activates every job in git.
- **Checks in code before a job is sent:** an operator from the list
  `scripts/openobserve_push_evals.sh` allows, a filter that is not empty and leaves out the caller
  `openobserve`, whose calls include the judge's own, a rate under a limit, and models under `ollama/`.
  Never `archive` or `manual_eval`.
- **A limit on what active jobs spend**, which the count from an experiment's preview does not give.
- Each report lists the active jobs.

## Problems

- P1: The agent can test a change once, but cannot watch how well an agent does from day to day.

## Goals

- G1: The operator sees a score that the analyst chose move over time.

## Outcomes

### O1: The trace analyst rewrites, starts and pauses eval jobs in three slots, and each report lists the active ones
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `scripts/openobserve_mint_service_login.sh`, `deployments/applications/secrets.tf`, `applications/cluster-maintainer/README.md`
- checked by: Go tests on the checks and the limits; after the deploy, scores of one job in OpenObserve
- seen by: operator

## Could invalidate this plan

- R1: An active eval job never scores a row that the `tool_calls` pipeline writes. The operator's own search job never scored one by itself. Not settled: needs a spike.
- R2: The share of spans that a rate below 1.0 picks is not what the rate says, so a limit on spending does not hold. Not settled: needs a spike.
