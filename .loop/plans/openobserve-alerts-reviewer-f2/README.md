---
type: plan
title: 'Plan: openobserve-alerts-reviewer-f2'
description: Deferred hardening from openobserve-alerts, reviewer finding f2 in review round 1.
tags:
- plan
- hardening
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T21:56:26+00:00'
slug: openobserve-alerts-reviewer-f2
status: draft
epic: grafana-to-openobserve
depends_on: []
priority: null
schema_version: '2.0'
---

# openobserve-alerts-reviewer-f2

Relayed from: openobserve-alerts, reviewer finding f2 in review round 1

## Intent

No spike ran `unless`, `or on()` or `unless on()` in OpenObserve's PromQL engine, yet ScrapeJobMissing, HAProxyDown and OpenObserveTraceIngestFailing depend on them. If the engine rejects them, those alerts never fire, and r12's Prometheus-stop check ('no ScrapeJobMissing or HAProxyDown') would still pass. Spike 3 also proved the stored-vs-file diff only on SQL log alerts, so a PromQL-only field (promql_condition, pending_period_sec) that comes back changed would PUT every apply and re-notify firing alerts. Before or at the apply, run each of the 32 queries through OpenObserve's /api/default/prometheus/api/v1/query and record status success, and check that the second apply logs no 'updating alert' line. at deployments/applications/openobserve/alerts/cluster-health.json.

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
changes, each in backticks, comma-separated (new: marks a file it creates,
private: a git-ignored file the operator supplies).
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
