---
type: verdict
title: 'Verdict: openobserve-log-dashboards reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-log-dashboards: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-10T12:50:07+00:00'
slug: openobserve-log-dashboards
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. Each of the 30 Grafana Loki panels has a same-titled SQL panel on stream `nomad` or `journal`, except "Live tail" and "Error tail", which are named in the description of `logs.json`. That makes 28 panels: 22 across 11 existing files and 6 in `logs.json`. The builder's report said 24 in the 11 files, which is a miscount. The files themselves are right. All 12 files default to relative 1h. The required `regexp_like` and `to_timestamp_micros` forms are used and pinned by tests. The gates are green. One wrong sentence in two descriptions is left, and it is not blocking.

## Checked

- `gate_stamp openobserve-log-dashboards`: green. Fingerprint e65fa5d6. pre_commit exit 0 and cli_tests exit 0. r1: 39 tests passed. r2: 26 passed. r3: 55 passed. r4: exit 0, 1552 tests, with kmctl check and the grep included. r5 is a judgment row for after the apply, so it was not checked.
- Read the whole test diff.
  - r1: `test_log_panels_are_every_grafana_file_with_a_loki_panel` pins the file set. `test_grafana_log_panel_has_a_sql_twin_on_a_log_stream` checks each Grafana `loki` panel for a twin that is SQL with stream_type logs, uses `fields.stream` nomad or journal, and reads only those streams in `FROM`. The escape works only in `logs.json` and only for the two titles, and each must be quoted in the description. This fails when the row's `fails_when` holds.
  - r2: the exact old sentences are checked across all dashboards, and the defaultDatetimeDuration dict is checked exactly.
  - r3: the LogQL, `job` and `re_match`+`\b` checks run over every log query. The PromQL test now leaves out only panels with `_is_log_panel`. The `logs.json` test checks for v8, no variables and 6 log panels.
- Wrote a script, run outside the repo, that printed each Grafana LogQL query beside its SQL twin. Each filter translates correctly: `task=~"x.*"` becomes `LIKE 'x%'`, and haproxy|consul and vault use UNION ALL over both streams. The narrower vault and registry word lists are kept, and the `[5m]`/`[1h]` stat windows are kept. topk(20) becomes ORDER BY count DESC LIMIT 20. The cluster-overview topk(15) panel shows every task, and its description says so. Panels filtered by template variables show every host and task, as the plan accepts.
- Checked that panel ids and layout `i` are unique in every tab and that no layouts overlap.
- Read every dashboard description. No stale log wording is left, and each names its log panels.
- Read the diffs of `.okf/components/openobserve.md` and `docs/reference/monitoring.md`. Both now say log panels are in OpenObserve, which matches the code.

## Findings

- f1 (docs, not blocking): the description of `logs.json` "Errors per task (5m windows)" says Grafana showed lines per second. Grafana used `count_over_time[5m]`, so it showed lines per 5-minute window. The `services.json` dashboard description says each error rate counts lines in the last 5 minutes. That is true of the stats but not of the "Error rate per service (5m)" timeseries, which counts per 5-minute bucket. Fixing the wording is enough.

## Notes

The live check that queries return lines is r5, a judgment row after the apply. The builder said several panels returned 0 rows right after logs started flowing. Their selectors match Grafana's, so r5 should be judged once the streams hold an hour of data.
