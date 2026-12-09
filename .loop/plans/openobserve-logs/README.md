---
type: plan
title: 'Plan: openobserve-logs'
description: Alloy sends every log line it ships to Loki to OpenObserve as well, into two streams, nomad and journal, with the ingest-only token it already uses for traces.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:31:54+00:00'
slug: openobserve-logs
epic: grafana-to-openobserve
depends_on: [alloy-durable-positions]
priority: null
schema_version: '2.0'
---

# openobserve-logs

Relayed from: none

## Intent

The operator decided on 2026-12-09 to move everything off Grafana to
OpenObserve and retire Grafana and Loki (epic `grafana-to-openobserve`). This
ticket moves the logs. Alloy (`deployments/infrastructure/services/alloy.hcl`,
a system job on all five nodes) ships two sources to Loki on ubuntu through
one `loki.write "default"`: Nomad alloc log files (`loki.source.file
"nomad_alloc"`) and journald (`loki.source.journal "journal"`). This ticket
sends every one of those lines to OpenObserve Enterprise v1.2.0 on orangepi4a
(`192.168.2.29:5080`) as well. Loki keeps receiving everything, unchanged,
until `grafana-loki-removal` removes it after a 7-day soak that compares daily
line counts per source.

Measured 2026-12-09: Loki takes about 1.0 GB/day, 4.6M lines (about 53 lines/s
across the cluster): about 806 MB from the alloc files and about 210 MB from
journald. OpenObserve uses about 404 MiB of its 1024 MB Nomad limit today
with traces and the dashboard metrics.

1. **Two streams, `nomad` and `journal`.** OpenObserve makes one stream per
   name and each stream costs memory, so the logs go into exactly two log
   streams named after their source, never one per job, task or node. Labels
   become columns, which cost no stream, so the search fields stay:
   `nomad` keeps `host`, `task`, `alloc_id` and `stream`; `journal` keeps
   `host`, `unit`, `nodename` and `level`. The old `job` label
   (`nomad`/`journald`) becomes the stream name. Grafana's Logs Explorer
   filters on `job`, `host` and `task`, so all three stay findable.
2. **Delivery: `otelcol.receiver.loki` into one OTLP/HTTP exporter per
   stream** (spike:openobserve-logs/1). Each source's `forward_to` gains an
   `otelcol.receiver.loki` beside `loki.write.default`, which stays byte for
   byte. Each receiver feeds its own `otelcol.exporter.otlphttp` with
   `endpoint = "http://192.168.2.29:5080/api/default"` (it appends
   `/v1/logs`), `headers = { "stream-name" = "nomad" }` or `"journal"`, and
   `auth = otelcol.auth.basic.openobserve.handler`, the auth block the trace
   exporter already uses. Every Loki label lands as a top-level column and
   the line lands unchanged in `body`; OpenObserve also adds `job`,
   `filename` and a few bookkeeping columns. `loki.write` to OpenObserve's
   Loki push endpoint was rejected: it ignores `stream-name` and puts every
   line in `default`, and it dropped 8 of 40 lines across a 70 s outage where
   the OTLP exporter's queue retried all 40. A 401 or a stopped OpenObserve
   drops or retries only the OpenObserve leg; the Loki leg got every line in
   both cases.
3. **Reuse Alloy's trace token.** Alloy already holds an org ingestion token
   named `alloy` at KV `default/alloy/openobserve`
   (`vault_kv_secret_v2.alloy_openobserve` in
   `deployments/infrastructure/secrets.tf`), minted by
   `terraform_data.openobserve_alloy_token` in
   `deployments/applications/secrets.tf` and rendered into
   `secrets/openobserve_token`. An org ingestion token is not bound to a
   signal type: the `prometheus` token ingests metrics through the same
   mechanism. A second token would buy a separate rotation for the same
   process on the same nodes and cost a second KV path, a second mint and a
   second template. So the logs leg reads the same `local.file
   "openobserve_token"`, and no Vault, mint or firewall change is needed
   (5080 already admits all five nodes).
4. **Trace links are not here.** Grafana links a JSON body's `trace_id` to
   OpenObserve at query time. Lifting it into a column for OpenObserve's log
   view is the stub `openobserve-log-trace-links`, split out because no
   service writes trace ids into its logs yet. This ticket sends the body as
   it is.
5. **Load.** OpenObserve took 52 lines/s (about 1 GB/day of message bytes)
   into `nomad` and `journal` for 15 minutes, beside a small trace and metric
   load, at a median of 315 MiB and a peak RSS of 427 MiB under a 1024 MB
   limit, about 20 MiB above idle, with no failed batch
   (spike:openobserve-logs/2). Disk per GB was not measured, so the builder
   records the `openobserve` bucket's growth a day after the apply. Alloy's
   extra leg was not measured either: the builder records each Alloy
   allocation's memory per node from Nomad's allocation stats before the
   apply and a day after, and if any node passes 230 MB of its 256 MB
   `memory_max` it raises that with the numbers, within what the node can
   give. Retention is OpenObserve's 30 days, the same as Loki.
6. **The first apply must not replay a burst older than 5 hours.**
   Re-registering Alloy starts a new allocation, and today its read
   positions live in the old allocation's directory
   (`--storage.path=/alloc/data/alloy`), so each node re-reads every alloc
   file from the top and 12 hours of journald. Into OpenObserve that is a
   problem twice over (spike:openobserve-logs/3): five senders replaying 12
   hours peaked at 920 of 1024 MiB with 503 `MemoryTableOverflowError`, and
   OpenObserve refuses every record older than 5 hours
   (`ZO_INGEST_ALLOWED_UPTO`) one record at a time inside an HTTP 200, so
   Alloy counts them delivered and they are lost without a log line. The
   OpenObserve leg cannot tail differently from the Loki leg, because both
   hang off the same source. So this ticket waits for
   `alloy-durable-positions`, which keeps Alloy's positions across a
   re-registration: with it, this apply replays nothing on either leg.
   `tail_from_end` on the file source was rejected: it applies to every file
   with no stored position, so each new allocation's `.stdout.0` and each
   rotated `.stdout.N` lost every line written before the next file-match
   sync, 0 of 5 in both cases (spike:openobserve-logs/4). As a backstop for a
   lost journal cursor, `loki.source.journal` gets `max_age = "1h"` (12h
   today): with no cursor, or one older than `max_age`, it seeks to now
   minus `max_age` (spike:openobserve-logs/4, from the source). The alloc
   files have no such bound, so a node whose positions are lost still
   replays its files from the top: OpenObserve refuses the lines older than
   5 hours without an error, and Loki takes duplicates. The plan accepts that
   for one node at a time.

The outcome that shows it worked: a line a Nomad task writes and a line
journald logs on any node are found in OpenObserve's `nomad` and `journal`
streams, filtered by host and task or unit, and the line count per stream
over the first full day after the apply is within 1% of Loki's per source.

## Problems

- P1: Every log line goes only to Loki, because Alloy's two log sources forward to a single `loki.write`, so OpenObserve holds no logs and Loki cannot be retired

## Goals

- G1: Every line Alloy ships to Loki also reaches OpenObserve, into two streams with the same search fields, through an ingest-only credential, with Loki's writer unchanged

## Outcomes

### O1: Alloy ships alloc-file and journald lines to OpenObserve's `nomad` and `journal` streams beside Loki
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/alloy.hcl`, `cli/tests/test_alloy.py`
- checked by: `uv run --directory cli pytest cli/tests/test_alloy.py` (both sources still forward to the unchanged `loki.write.default`, each also forwards to an OpenObserve leg that names its stream, the leg authenticates with the token read from `secrets/openobserve_token`, never a literal, each exporter sets its `stream-name` header, `loki.write.default` is byte for byte as before, the journal source has `max_age = "1h"`, and the file source sets no `tail_from_end`); after the apply, a test line logged by a Nomad task and by `logger` on each node found in OpenObserve by host, no line in OpenObserve older than an hour before the apply, Alloy's memory per node recorded from Nomad stats, and the count per stream over the first full day after the apply within 1% of Loki's per source
- seen by: operator

### O2: The knowledge bundle and docs show logs going to OpenObserve beside Loki
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/components/observability-pipeline.md`, `.okf/components/openobserve.md`, `docs/how-to/ship-python-logs-to-loki.md`
- checked by: `kmctl check` and `just pre_commit`
- seen by: operator

## Could invalidate this plan

- R1: Alloy v1.19.2 may have no way to deliver Loki-pipeline log entries to OpenObserve Enterprise v1.2.0 that keeps the labels as columns, puts each source in its own named stream and authenticates with the `o2oi_` ingestion token. Settled by spike:openobserve-logs/1: `otelcol.receiver.loki` into one `otelcol.exporter.otlphttp` per stream with a `stream-name` header and `otelcol.auth.basic` landed every line in `nomad` and `journal` with the labels as columns; `loki.write` to the Loki push endpoint ignores `stream-name`; a 401 or a 70 s outage left the Loki leg delivering every line.
- R2: At about 1 GB/day and 53 lines/s into two streams, OpenObserve may pass its 1024 MB limit on orangepi4a (404 MiB used today). Settled by spike:openobserve-logs/2: 52 lines/s into `nomad` and `journal` beside a small trace and metric load held a median of 315 MiB and a peak of 427 MiB, about 20 MiB above idle, with no failed batch. Alloy's extra memory per node is not a plan risk: the builder measures it after the apply (Intent 5).
- R3: The apply could replay every alloc file and 12 hours of journald on all five nodes at once, because a re-registration loses Alloy's positions. That burst came within 100 MiB of OpenObserve's limit, and OpenObserve dropped every line older than 5 hours without an error (spike:openobserve-logs/3). Settled by the dependency on `alloy-durable-positions`, which keeps positions across a re-registration so the apply replays nothing. `tail_from_end` was rejected because it drops the first lines of every new or rotated alloc file (spike:openobserve-logs/4). Residual, accepted by this plan: a node whose positions are lost replays at most an hour of journald (`max_age = "1h"`, spike:openobserve-logs/4) but all of its alloc files, and OpenObserve drops the lines older than 5 hours from that replay.
