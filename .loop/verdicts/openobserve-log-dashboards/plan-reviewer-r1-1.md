---
type: verdict
title: 'Verdict: openobserve-log-dashboards plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-log-dashboards: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-10T06:12:12+00:00'
slug: openobserve-log-dashboards
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. The panel count (30 Loki panels in 12 files, split as the plan says), the column set and the SQL forms are backed by the repo and by both spikes. Two things need another look. First, an unlisted risk: nobody has measured whether 24-hour log queries fit in OpenObserve's 1024 MiB. Second, O1's test passes today for most panels because the existing descriptions already quote the log panel titles.

## Checked

- Counted the panels whose datasource is `loki` in `deployments/infrastructure/services/grafana/*.json` and printed every LogQL expression: 30 panels, distributed as the Intent says. Every expression maps onto a translation rule in the plan. That includes Ingress and vault (journald OR nomad, read with UNION ALL), the `$source`/`$pattern`/`$host` variables in logs.json (dropped, since there are no template variables) and node-detail's `$nodename`.
- Spike 1 (R1): real `loki.source.journal` and the `nomad_alloc` source sent to v1.2.0. Every planned column landed. Null `unit`/`level` and `job = loki.source.journal.journal` are handled in the prose. The risk is settled within its stated limits.
- Spike 2 (R2): regexp_like with `\b`, histogram counts by task and host, top-20, newest-100 LIKE, UNION ALL, the `to_timestamp_micros` window, and a v8 logs dashboard round-tripped through the API. The risk is settled for query shape, though only on 360 lines.
- `cli/tests/test_openobserve_dashboards.py`: `test_metrics_dashboard_is_v8_with_promql_panels_only` asserts that every panel is promql, so it has to change. The plan lists the test file in touches and says the PromQL check will cover only the non-log panels. `_promql_panels` filters by queryType, so the keep-list and lowercase tests are unaffected. `test_service_dashboard_has_no_template_variables` exists.
- `scripts/openobserve_push_dashboards.sh` pushes every file in the folder, so `logs.json` goes out with no script change.
- `deployments/applications/services/openobserve.hcl`: memory = 1024 and 30-day retention. openobserve-logs plan: about 4.6M lines and 1 GB per day, and a replay peak of 999 MiB VmHWM.
- 2.0 facts: one problem, one goal. O1 is a behaviour that ships alone, and O2 is support that needs O1. Touches cover the dashboards folder, the new logs.json and the test. They match the prose.

## Findings

- p1 (missing): the spikes proved the query shapes on 360 lines. They did not test real volume against a 1024 MiB job whose margin is already thin. A regex scan over a day of `nomad` bodies, run by several panels at once when a dashboard opens, is the load most likely to OOM-kill OpenObserve, and that takes all ingest down with it. A spike should answer this: seed one day's volume (about 4.6M lines across `nomad` and `journal`, with realistic body lengths) into OpenObserve Enterprise v1.2.0 under a 1024m memory limit. Then run the Services and Cluster Overview log panel queries at the same time over 24 h, and record peak memory, latency and whether any query fails. If it does not fit, the plan needs shorter default windows or fewer regex panels. Either way, the plan should state the result as a risk.
- p2 (test-mismatch): the twin-or-quoted-reason check is copied from the metrics test. Here it is close to empty, because 10 of the 12 OpenObserve files already quote their log panel titles in their descriptions (services.json quotes only its two rate panels). The check must allow the quoted path only for "Live tail" and "Error tail", or assert that the 'come with loop ticket openobserve-log-dashboards' and 'logs are not in OpenObserve' sentences are gone. Otherwise the check proves nothing.

## Notes

The UI rendering limit in spike 2 (checked through the API only) is fine to leave to the build and the operator's post-apply check. openobserve-logs is not built yet. Spike 1 cut its sources from alloy.hcl at HEAD with the planned OTLP leg, so this ticket's column assumptions follow that plan as written.
