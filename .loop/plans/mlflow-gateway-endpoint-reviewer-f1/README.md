---
type: plan
title: 'Plan: mlflow-gateway-endpoint-reviewer-f1'
description: Deferred hardening from mlflow-gateway-endpoint, reviewer finding f1 in review round 1.
tags:
- plan
- hardening
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-30T15:02:14+00:00'
slug: mlflow-gateway-endpoint-reviewer-f1
status: draft
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# mlflow-gateway-endpoint-reviewer-f1

Relayed from: mlflow-gateway-endpoint, reviewer finding f1 in review round 1

## Intent

MLFLOW_TRACKING_PASSWORD carries the internal gateway token past MLflow's own strip of _MLFLOW_INTERNAL_GATEWAY_AUTH_TOKEN from Assistant subprocesses (assistant_subprocess_env strips only that name and the delegation key), so enabling the remote Assistant later would hand tool commands a credential that acts as any user on /gateway/. Not reachable today because MLFLOW_ENABLE_REMOTE_ASSISTANT is unset and every caller comes through HAProxy; record the trade-off in ADR 0038's Consequences or the mlflow component's Traps. at deployments/applications/services/mlflow.hcl:135.

## Problems

<!-- One line per problem this ticket fixes: - P1: text. Every problem is
fixed by at least one outcome. -->

- P1: The problem this ticket fixes, in one line.

## Goals

<!-- One line per goal the fixes serve: - G1: text. Every goal is served by
at least one outcome. -->

- G1: What fixing it serves, in one line.

## Outcomes

<!-- One block per outcome: a heading ### O1: what changes, then exactly these
one-line bullets. kind: behaviour (stands alone), support (serves another
outcome) or follow-up. goal: a G id. fixes: a P id. needs: none, or the O ids
it needs first, comma-separated. touches: the paths, CLI verbs or keys it
changes, each in backticks, comma-separated (new: marks a file it creates).
checked by: the test or check that shows it. seen by: operator, calling code
or nobody. loopctl plan lint writes these to .loop/plans/SLUG/facts.json. -->

### O1: What changes, in one line
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `loopctl verb`
- checked by: the test that shows it works
- seen by: operator

## Could invalidate this plan

- none
