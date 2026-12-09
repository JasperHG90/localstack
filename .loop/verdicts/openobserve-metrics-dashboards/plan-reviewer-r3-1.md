---
type: verdict
title: 'Verdict: openobserve-metrics-dashboards plan-reviewer round 3'
description: 'plan-reviewer verdict for round 3 of openobserve-metrics-dashboards: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T14:58:21+00:00'
slug: openobserve-metrics-dashboards
pass: plan-reviewer
round: 3
body_schema: verdict/1
---

## Summary

p3, p4 and p5 are resolved, and p1 and p2 stay resolved. One new premise gap remains (p6). The real allocation gauges, `nomad_client_allocations_*`, count allocations per node and have no job label. The Grafana and OpenObserve panels, plus the Nomad dashboard's template variables, filter or group by `exported_job`. Renaming the metric alone therefore leaves those panels empty and breaks the variables. The fix is a revision that decides how each per-job allocation panel is rebuilt. It does not need a rethink.

## Checked

- Round 2 verdict and the revised plan. p3: the keep list is written in Prometheus case and compared lowercased both ways in O2's test (eval r2). p4: O1's check now covers only its own config and token, and O2 needs O1. p5: P3/G3/O3 and eval r5 cover the name fixes, the dropped panels and the event-only panels.
- I read the Grafana expressions in nomad.json, cluster-overview.json and seaweedfs.json. In nomad.json, the `exported_job`, `task_group` and `node_class` variables come from `label_values(nomad_client_allocs_running, ...)` with allValue `.+`. The Running allocs, Failed and Allocations by status panels filter `exported_job=~"$exported_job"`. In cluster-overview.json, the Service health panel's query B is `max by (exported_job)(nomad_client_allocs_running{exported_job=~"vault|registry|..."})`.
- Nomad's documented `nomad.client.allocations.{running,pending,blocked,migrating,terminal}` gauges carry node labels (node_id, datacenter, node_class) and no job. The per-allocation `nomad_client_allocs_cpu_total_percent` and `_memory_rss` do carry the job, which shows up as `exported_job` after scraping. I could not reach live Prometheus to confirm the label set, so a spike should confirm it.
- Problems, Goals and Outcomes against the prose. P3/G3/O3 match intent item 3. O3 needs nothing, and O2 needing only O1 is right, because O2's panel-parity test is met either by a twin panel or by a named reason. Touches name files that exist (`cli/tests/test_grafana_openobserve_links.py`, `test_openobserve_dashboards.py`). No mismatch found.

## Findings

- p1: resolved. Memory is still checked at 900 MiB with a way to raise the limit.
- p2: resolved. The keep list limits ingest.
- p3: resolved. Case is handled on both sides of the comparison.
- p4: resolved. O1 now ships alone.
- p5: resolved. Each missing metric now has a decision: real name, dropped with a reason, or event-only with a note.
- p6: renaming to `nomad_client_allocations_*` loses the job dimension, which the variables, the job filters and Cluster Overview's per-job service-health column all depend on. As written, O3's check ("allocation ... panels drawing data in Grafana") and O2's check ("every panel drawing data") fail for these panels. The revision must say what replaces each one, update the variable sources, and add the replacement metric to the keep list. A spike should answer: what labels does live `nomad_client_allocations_running` carry, and which emitted per-job metric can count running allocations per `exported_job`?

## Notes

The figures of 27 names and 1,365 series predate the name changes. The keep list now gains about five allocation names and the broker gauge, and loses three. Load stays small, so this is not a finding. R2's example `nomad_raft_leader_lastcontact` is now a metric the plan drops.
