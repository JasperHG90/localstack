---
type: verdict
title: 'Verdict: openobserve-metrics-dashboards reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-metrics-dashboards: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-09T15:31:02+00:00'
slug: openobserve-metrics-dashboards
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The remote_write, token plumbing, keep list, Grafana Nomad fixes and tests match the plan and the eval, and the gates are green. One real defect stands in the way of r4. The three PromQL table panels in the OpenObserve dashboards use `promql_table_mode: "single"`. In OpenObserve v1.2.0 that mode shows one series at a time as timestamped rows, not one row per job like the Grafana twins. Fixing it means changing three strings to `"all"` and adding a test that pins the mode. There is also one small doc label to fix.

## Checked

- `gate_stamp openobserve-metrics-dashboards` came back green on fingerprint b0da256d…: pre_commit exit 0, cli_tests exit 0, r1 passed (7 tests), r2 passed (11), r3 passed (1066, including kmctl check) and r5 passed (31).
- **r1:** I read `prometheus.hcl`. `remote_write` is a top-level key in the same heredoc as `global`/`scrape_configs`. Its URL is `/api/default/prometheus/api/v1/write` on 192.168.2.29:5080. `password_file` is `/secrets/openobserve_token`, which a one-line template renders from `${openobserve_token_secret}`, and `services.tf` binds that to `vault_kv_secret_v2.prometheus_openobserve.path`. The KV placeholder is "unset" with disable_read and ignore_changes, the same as alloy_openobserve. `terraform_data.openobserve_prometheus_token` calls the mint script with path `default/prometheus/openobserve` and name `prometheus`, triggered by timestamp(). Each r1 test would fail if its clause broke: a literal password, a wrong path, an empty placeholder, a missing disable_read, or no mint.
- **r2:** I listed every panel and query of the three new dashboards next to their Grafana twins. Every Grafana prometheus panel has a twin with the same title and query, with names lowercased. The Loki panels and the three dropped Nomad panels are named in the descriptions. I checked `fixtures/promql.py` against every expression (vector(), by(...), histogram_quantile, unary minus, `or`). The keep list has 26 Prometheus-case names, and their lowercased set equals the charted set. Relabel regexes are anchored, so `up` matches only `up`. The plan says 27 names, and the 27th was nomad_raft_leader_lastcontact, which the change drops along with its panel.
- **OpenObserve panel shape:** I verified it against strings of the `openobserve-enterprise:v1.2.0` binary. `{label}` legend substitution and multi-series `metric` panels (a grid) are right. Table mode is wrong (f1): `buildRows` in "single" mode pushes `{timestamp, value, __legend__}` and the view filters on one legend, while "all" pushes `{...metric, value}` per series with `table_aggregations`.
- **r5:** I read the Grafana diffs for nomad.json, cluster-overview.json, services.json and embark.json. A grep of the whole repo (excluding .loop and tests) finds no remaining non-emitted name outside descriptions. The tests cover every Grafana dashboard, the per-node selectors, Service health, Running allocs, the variables, the eval queue and the dropped-panel description.
- **r4 (judgment, set-up only):** after f1, the change sets r4 up to pass. Units match the Grafana twins (bps is OpenObserve's bytes/s), the default range is 24h, and the restart and OOM descriptions are there. The memory note in openobserve.md is left for after the apply, as the plan says.
- **Consistency:** ADR 0047 is a draft and its MUSTs match the code. The component page, docs/reference/monitoring.md, cluster-c4.md, summary.md and the drawio and PNG (I viewed the PNG) agree with the change, except for f2.

## Findings

- **f1 (bug, blocking):** the table panels need `promql_table_mode: "all"`, plus a test in test_openobserve_dashboards.py that pins it for every PromQL table panel. Without that, Service health, Restarts and OOM kills show one series' history at a time instead of a row per job, so r4's same-shape check fails.
- **f2 (docs, non-blocking):** retitle the component, for example 'OpenObserve, the trace and dashboard-metrics store', and relabel the diagram's S3 edge to say traces and metrics, then re-export the PNG.

## Notes

- `.okf/summary.md` also reworded two unrelated lines, probably to stay under its 500-word budget. That is harmless.
- The services.json 'running' column now counts distinct alloc_ids instead of taking a max over a gauge that does not exist. That is the right source.
