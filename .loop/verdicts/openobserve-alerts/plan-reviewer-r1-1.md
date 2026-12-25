---
type: verdict
title: 'Verdict: openobserve-alerts plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-alerts: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T19:19:47+00:00'
slug: openobserve-alerts
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The four risks are settled by spikes 1, 3, 6 and 7, and the evidence answers each one. The approach (PromQL alerts pushed from git with find-by-exact-name and PUT-only-if-changed) holds. Three open points could still break the plan as written. The stream_name rule makes some alerts fail to exist (p1). The message design with one template has no evidence behind it (p2). The series budget uses a baseline the dependency replaces (p3). None needs a rethink, so the verdict is fail, not reject.

## Checked

- Spike READMEs, run scripts and stdout for 1, 3, 6 and 7. Spike 6's sink output confirms one message per series under promql_multi_alert, that absent() fires, and that a missing label prints as the literal `{instance}`. Spike 6 and 7 alert bodies all use stream_name "up" for queries on other metrics.
- alert-rules.yaml: 35 rules, 3 Tempo, so 32 move. All are Prometheus. Their label sets differ, and several have none (sum(), the vector(0) arithmetic rules). All use noDataState OK, which matches 'empty means nothing fires'.
- prometheus.hcl keep list (26 names) and the keep-list test in cli/tests/test_openobserve_dashboards.py. cli/tests/fixtures/promql.py exists.
- The openobserve-service-dashboards plan: its 3,000-series cap, the [__name__, job] keep shape, the bifrost_unmonitored_keys variable it already adds, and that it leaves the alert names to this ticket.
- The Problems, Goals and Outcomes match the prose: O3 is the one behaviour, O4 waits on O3, and the touches cover the files the prose names.

## Findings

- p1: stream_name does not have to match the query (spikes 6 and 7). Tying it to the first metric, and skipping when that stream is missing, keeps alerts on lazily created counters from existing until after the event they watch for.
- p2: one destination and one template cannot print per-rule labels or per-rule summaries unless v1.2.0 has a per-alert variable or override. No spike tested that. A spike should answer it before the build.
- p3: the series baseline is ADR 0047's 1,365, but the dependency raises it to a 3,000 cap. This plan adds names with no limit and no lever.

## Notes

These points are for the builder, not findings. Gate HAProxyDown on Prometheus being present as well, or one Prometheus outage sends it beside PrometheusDown. Each alert's promql_condition must match every value its filtered query returns: up == 0 returns 0, absent() returns 1, and the threshold rules return their own values. Rewriting OpenObserveTraceIngestFailing without `bool` changes its arithmetic into and/or logic, so it needs a careful test.
