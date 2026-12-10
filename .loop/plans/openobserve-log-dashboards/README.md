---
type: plan
title: 'Plan: openobserve-log-dashboards'
description: Rebuild every Grafana log panel as an OpenObserve SQL panel over the nomad and journal log streams openobserve-logs creates, and the Logs Explorer as an OpenObserve dashboard.
slug: openobserve-log-dashboards
epic: grafana-to-openobserve
depends_on: [openobserve-logs, openobserve-service-dashboards]
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:36:11+00:00'
---

# openobserve-log-dashboards

Relayed from: none

## Intent

Split from `openobserve-service-dashboards` by the operator on 2026-12-09.
That ticket and `openobserve-metrics-dashboards` rebuilt the metric panels of
twelve Grafana dashboards in OpenObserve and named their Loki panels as left
out "because logs are not in OpenObserve". This ticket adds those log panels,
and rebuilds the all-Loki Logs Explorer, once `openobserve-logs` has put the
logs in OpenObserve. Grafana and Loki go later in `grafana-loki-removal`.

Counted 2026-12-10: 30 Loki panels in 12 files under
`deployments/infrastructure/services/grafana/`. Services has 10, the Logs
Explorer 8, Cluster Overview 3, and Bifrost, Embark, Ingress, NATS, Node
Detail, Nomad, OpenViking, PostgreSQL and Retrieval Quality one each. Each
becomes an OpenObserve SQL panel (`queryType: "sql"`,
`stream_type: "logs"`) with the Grafana title, in the same-named file in
`deployments/applications/openobserve/dashboards/`. The existing push
(`scripts/openobserve_push_dashboards.sh`, run on every applications apply)
carries them, so no Terraform or script change is needed.

The translation, on the columns spike:openobserve-log-dashboards/1 found and
the query forms spike:openobserve-log-dashboards/2 checked:

- `{job="nomad", ...}` reads stream `nomad`, `{job="journald", ...}` reads
  stream `journal`. No query filters on `job`: in `journal` it holds
  `loki.source.journal.journal`, the component id, not `journald`.
  `task=~"bifrost.*"` becomes `task LIKE 'bifrost%'`, and `unit=~"vault.*"`
  becomes `unit LIKE 'vault%'`. The line is `body`. `unit` and `level` are
  null on journald entries that lack them, so a top-units table shows such
  lines with an empty unit.
- A logs panel becomes a table of the newest 100 lines, `_timestamp`,
  `host`, `task` or `unit`, and `body`, `ORDER BY _timestamp DESC LIMIT
  100`. A `nomad` line's `_timestamp` is when Alloy read it, and a `journal`
  line's is journald's own time.
- A rate or count over time becomes `count(*)` per `histogram(_timestamp)`
  bucket, broken down by `task` or `host` where Grafana sums by them. The
  y axis reads lines per bucket, not lines per second, and the panel's
  description says so.
- An error match **MUST** be written `regexp_like(body,
  '(?i)\b(error|exception|traceback|panic|fatal)\b')`, with the narrower
  word lists of the vault and registry stats in the same form. `re_match`
  with `\b` matches nothing in OpenObserve v1.2.0.
- A stat over a fixed window, such as Grafana's `[5m]` and `[1h]`, **MUST**
  bound time as `to_timestamp_micros(_timestamp) >= now() - interval '5
  minutes'`. A bare `_timestamp >= now() - ...` is refused with HTTP 400.
- A `topk(20, ...)` table becomes `GROUP BY` with `ORDER BY count DESC LIMIT
  20`.
- A panel that reads both sources (Ingress's "HAProxy / Consul logs",
  Services' "vault logs") reads both streams with `UNION ALL`.

Every dashboard that gets a log panel, the 11 existing files and `logs.json`,
**MUST** default to the last hour: `defaultDatetimeDuration` at the top level
of the v8 JSON holds `"type": "relative"` and `"relativeTimePeriod": "1h"`
(the files hold `"24h"` today), and a test pins it. Memory sets that bound.
Opening the 13 Services and Cluster Overview log panels at once over 24
hours of real volume (4.6M lines) took OpenObserve to 983 MiB of its 1024 MiB
on the second open, and two tabs OOM-killed it
(spike:openobserve-log-dashboards/4). Only a 1-hour default held: 468, 528
and 583 MiB over three opens, and 678 with two tabs. 6 hours went past 900,
and no `ZO_*` setting tried made 24 hours fit
(spike:openobserve-log-dashboards/5). Their metric panels open on the last
hour too.

This plan assumes OpenObserve runs with 1536 MB, which `openobserve-logs`
sets (its Intent 7 and O3), and this ticket depends on it. At 1536 MB a
24-hour range picked by hand in the UI held with no OOM: three opens peaked
at 1028, 1022 and 1055 MiB and two tabs at 1237
(spike:openobserve-logs/9). The 1-hour default stays, for margin.

What this leaves, plainly: at 1536 MB the 1-hour peaks level off near
700 MiB over 60 opens (spike:openobserve-logs/10). Two 24-hour tabs picked
by hand while the Databases spans run peaked at 1361 MiB, 19 MiB under the
1380 bar (spike:openobserve-databases-view/4).

OpenObserve dashboards here carry no template variables (pinned by
`test_service_dashboard_has_no_template_variables`), so the panels that
Grafana filters by `$host`, `$task`, `$nodename` or `$task_group` show every
host and task, with those as columns.

The Logs Explorer becomes a new `logs.json` dashboard titled `Logs` with six
panels: log volume overall, by task and by host, errors per task, and the top
noisy journald units and Nomad tasks. Its "Live tail" and "Error tail" are
left out, which the operator accepted on 2026-12-09: OpenObserve's Logs page
does tail and search. The description names both and says why. Each other
dashboard's description drops its "logs are not in OpenObserve" or "come with
loop ticket openobserve-log-dashboards" sentence, so "Live tail" and "Error
tail" are the only log panels left out by a quoted reason.

The outcome that shows it worked: after the applications apply, every one of
the 28 kept log panels shows lines or counts for the last hour.

## Problems

- P1: The Grafana dashboards' 30 log panels are LogQL over Loki, which `grafana-loki-removal` retires, and their OpenObserve twins leave them out

## Goals

- G1: The operator reads each service's logs and log error rates in OpenObserve dashboards kept in git

## Outcomes

### O1: Every Grafana log panel has a same-titled OpenObserve SQL panel or a quoted reason, and the Logs dashboard exists
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/openobserve/dashboards/logs.json`, `deployments/applications/openobserve/dashboards`, `cli/tests/test_openobserve_dashboards.py`
- checked by: `uv run --directory cli pytest cli/tests/test_openobserve_dashboards.py` (for each of the 12 Grafana files, every panel whose datasource type is `loki` has a same-titled OpenObserve panel with `queryType: "sql"` and `stream_type: "logs"` on stream `nomad` or `journal`, the quoted-title escape allowed only for "Live tail" and "Error tail" in `logs.json`; no description holds "logs are not in OpenObserve" or "come with loop ticket openobserve-log-dashboards"; each of the 12 files sets `defaultDatetimeDuration` to relative `1h`; no OpenObserve query holds LogQL, filters on `job`, or uses `re_match(` with `\b`; the PromQL-only check covers the non-log panels; `logs.json` is v8 with no template variables); after the apply, every kept log panel showing lines or counts for the last hour
- seen by: operator

### O2: The knowledge bundle and the monitoring reference say log panels are in OpenObserve
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/components/openobserve.md`, `docs/reference/monitoring.md`
- checked by: `kmctl check` and `just pre_commit`
- seen by: operator

## Could invalidate this plan

- R1: The plan assumes the columns `openobserve-logs` plans: stream `nomad` with `host`, `task`, `alloc_id`, `stream` and the line in `body`, and stream `journal` with `host`, `unit`, `nodename`, `level` and `body`, each with `_timestamp`. Settled by spike:openobserve-log-dashboards/1: with the real `loki.source.journal` and the `nomad_alloc` source cut from `alloy.hcl`, every planned column landed. `unit` and `level` can be null, `job` in `journal` is `loki.source.journal.journal` so no query filters on it, and a `nomad` line's `_timestamp` is when Alloy read it. Limits: local docker, one run, 360 invented lines.
- R2: OpenObserve Enterprise v1.2.0 SQL on a logs stream may not express the panels: a case-insensitive word-boundary regex on `body`, `count(*)` per `histogram(_timestamp)` broken down by `task` or `host`, a top-20 `GROUP BY` table, a newest-lines table, a stat over a fixed window, and one panel reading both `nomad` and `journal`. Settled by spike:openobserve-log-dashboards/2: every shape returned exact results, `UNION ALL` works across the two streams, and a v8 dashboard with `stream_type: "logs"` panels saved and read back unchanged, given two forms the plan states: `regexp_like(body, '(?i)\b(...)\b')`, since `re_match` with `\b` matches nothing, and `to_timestamp_micros(_timestamp) >= now() - interval '5 minutes'`, since a bare `_timestamp` comparison gives HTTP 400. Limits: one run, checked through the API, not rendered in the UI.
- R3: Log panels over a day of real volume may not fit in OpenObserve's memory: a dashboard opens all its panels at once, and an OOM kill stops all ingest. Under 1024 MB, the 13 Services and Cluster Overview log panels over 24 hours reached 983 MiB on the second open and two tabs OOM-killed OpenObserve (spike:openobserve-log-dashboards/4); at 1 hour they peaked at 468 to 583 MiB, 678 with two tabs, and no `ZO_*` setting tried made 24 hours fit (spike:openobserve-log-dashboards/5). This plan assumes the 1536 MB that `openobserve-logs` sets, and keeps a 1-hour default range. At 1536 MB, 24-hour opens peaked at 1028, 1022 and 1055 MiB and two tabs at 1237, with no OOM (spike:openobserve-logs/9). At 1 hour the peaks level off: 60 opens 60 s apart under 1536m peaked at 545, 605, 650, 680, 655 and 696 MiB per ten opens, and ten opens after 10 minutes idle peaked at 649 (spike:openobserve-logs/10, exit 0), so spike:openobserve-logs/9's 5 MiB-per-open climb does not continue. Picking 24 hours by hand on two tabs while the Databases spans of openobserve-databases-view also run peaked at 1361 MiB, 19 MiB under the 1380 bar (spike:openobserve-databases-view/4); the 1-hour default keeps normal use far below that.
