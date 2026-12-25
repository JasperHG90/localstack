---
type: verdict
title: 'Verdict: openobserve-metrics-dashboards reviewer round 2'
description: 'reviewer verdict for round 2 of openobserve-metrics-dashboards: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-09T15:40:36+00:00'
slug: openobserve-metrics-dashboards
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1 is fixed. All three OpenObserve PromQL table panels now set `promql_table_mode: "all"` with `table_aggregations: ["last"]`, so each one shows one row per series, like its Grafana twin. A new parametrized test pins this on every PromQL table panel in all three metrics dashboards. The gates are green. f2 is fixed too.

## Checked

- `gate_stamp openobserve-metrics-dashboards` came back green on fingerprint 3bc36b2e…: pre_commit exit 0, cli_tests exit 0, r1 passed (7), r2 passed (14, up from 11 with the new parametrized test), r3 passed (1069, including kmctl check) and r5 passed (31).
- **f1:** a grep found three `"type": "table"` panels across the dashboards: Service health (cluster-overview.json:408), Restarts top 15 (nomad.json:600) and OOM kills (nomad.json:658). Each one now has `"all"` and `["last"]`. I checked these against OpenObserve's `convertPromQLTableChart.ts` in the spike's source checkout. In "all" mode, `buildRows` pushes one row per series, `{...metric, value}`, with the value from `applyAggregation(values, agg)`, and "last" is the default aggregation, so it is valid. Service health has two queries. In "all" mode the code loops over every query's series, so both the `up` targets and the running-alloc counts become rows.
- **Test:** `test_metrics_dashboard_tables_show_one_row_per_series` is parametrized over `METRICS_DASHBOARDS` (cluster-overview, nomad, seaweedfs). It filters `_promql_panels` on `type == "table"` and asserts both keys. Setting any table back to "single", or leaving out the key, fails it with a KeyError or an assertion error. The trace dashboard (openviking-traces.json) has no PromQL panels, so leaving it out is correct.
- **f2:** the openobserve.md title reads 'OpenObserve, the trace and dashboard-metrics store', and the drawio S3 edge reads 'Stores traces and metrics in'.

## Findings

- **f1:** resolved. See the three panels and the new test above.
- **f2:** resolved. The title and the edge label are corrected.

## Notes

r4 is still a judgment to make after the apply, on the live dashboards.
