---
type: verdict
title: 'Verdict: openobserve-logs plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-logs: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T19:22:09+00:00'
slug: openobserve-logs
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds up: the otel fan-out (spike 1), the two-stream layout, reusing the token, and waiting on alloy-durable-positions for the first apply. Two premises need fixing before build. First, the load evidence for R2 was gathered with batched requests, but the plan builds per-line requests with no batch processor (p1). Second, the R3 residual assumes OpenObserve drops replayed alloc lines as too old. Alloc lines are stamped at read time, so none are dropped, and the 'acceptance' is not the operator's (p2).

## Checked

- Read the plan, facts.json (matches the prose), and the empty eval rows.
- Read all four spike READMEs and spike 1's Alloy config, which has no batch processor.
- Read deployments/infrastructure/services/alloy.hcl. Neither source has a timestamp stage. The trace path uses `otelcol.processor.batch`. The token is read via `local.file`, and `max_age` is 12h today.
- Read the dependency plan alloy-durable-positions. It is a draft and does not yet say where positions go, but its O1 promises that positions survive a re-registration, which is what R3 relies on.
- Confirmed that every file in `touches` exists.
- Checked 2.0 facts: O1 is a behaviour that ships alone, O2 is support and needs O1, the single problem has a single cause, and the touches match the prose. No mismatch.

## Findings

- p1: Spike 2's batched `_json` load is the only evidence for R2. The plan's otelcol.receiver.loki to otlphttp chain has no batching, so each line becomes its own request. That load, and how long the queue lasts through an outage, were never measured.
- p2: Without a timestamp stage, alloc-file lines carry read-time timestamps. A full alloc replay is therefore accepted into OpenObserve, not refused. The residual's size is unknown, and no operator accepted it. The line 'accepted by this plan' reads as a risk acceptance, not a scope statement, and an agent cannot make one.

## Notes

Not a finding: `max_age = "1h"` also changes the Loki leg. If Alloy is down for over an hour while its node stays up, journald lines older than an hour are now lost on both legs, where today 12h survive. /run/log/journal is volatile, so reboots are unaffected. This is worth one sentence in the plan, since the Intent says Loki keeps receiving everything unchanged.
