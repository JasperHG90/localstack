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
(`192.168.2.29:5080`) as well. Loki keeps its writer unchanged and keeps
receiving every line (Intent 6 names the one change to its journal backlog)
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

   `otelcol.receiver.loki` hands on each entry as its own record, so each
   stream also gets an `otelcol.processor.batch` between its receiver and
   its exporter, as the trace path has, with `timeout = "5s"`: about one
   request per stream per node every 5 seconds instead of one per line.
   Each batch also sets `send_batch_max_size = 2000`, so a replay (Intent 6)
   reaches OpenObserve in requests no larger than the about 2,000-line
   batches spike:openobserve-logs/5 measured. Each exporter sizes its retry and queue to ride out a 10-minute OpenObserve
   outage at 53 lines/s without dropping a line:
   `retry_on_failure { max_elapsed_time = "15m" }` (the default gives up
   after 5 minutes) and `sending_queue { queue_size = 1000 }`, which counts
   batches, so at one batch per 5 seconds it holds about 80 minutes. A node
   carrying all 53 lines/s queues about 32,000 lines, about 7 MB, in a
   10-minute outage.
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
   (spike:openobserve-logs/2). Alloy's planned leg costs it no more: five
   Alloy v1.19.2 sharing 52.6 lines/s made 2.02 requests/s of 26.5 lines
   each, at a docker-stats median of 341 MiB and 0.3% CPU, and a 10-minute
   OpenObserve outage lost 0 of 82,662 lines, with peaks of 635 MiB in
   docker stats and 498 MiB VmHWM after the restart
   (spike:openobserve-logs/6). Disk per GB was not measured, so the builder
   records the `openobserve` bucket's growth a day after the apply. Alloy's
   extra leg was not measured under the production limit. Nomad memory
   oversubscription is off on this cluster (`.okf/nodes/orangepi4a.md`), so
   Alloy's `memory_max = 256` grants nothing and its hard limit is
   `memory = 128`. In spike:openobserve-logs/6, Alloy with no limit
   reached 202 MiB per container, which says only that a Go process with
   no cap grows; it is not a measurement under 128. The builder records each Alloy
   allocation's memory per node from Nomad's allocation stats before the
   apply and a day after, and if any node passes 115 MB of its 128 MB
   `memory` it raises that with the numbers, within what the node can
   give. Retention is OpenObserve's 30 days, the same as Loki.
6. **The first apply must not replay a burst older than 5 hours.**
   Re-registering Alloy starts a new allocation, and today its read
   positions live in the old allocation's directory
   (`--storage.path=/alloc/data/alloy`), so each node re-reads every alloc
   file from the top and 12 hours of journald. Into OpenObserve that is a
   problem twice over (spike:openobserve-logs/3): five senders replaying 12
   hours of journal lines peaked at 920 of 1024 MiB with 503
   `MemoryTableOverflowError`, and OpenObserve refuses every record older
   than 5 hours (`ZO_INGEST_ALLOWED_UPTO`) one record at a time inside an
   HTTP 200, so Alloy counts them delivered and they are lost without a log
   line. Journal lines keep their own time and hit that refusal; alloc-file
   lines are stamped when read, so their replay is all accepted. The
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
   minus `max_age` (spike:openobserve-logs/4, from the source). The same
   bound cuts Loki's journal backlog: if Alloy is down for more than an hour
   while its node stays up, journald lines older than an hour are lost on
   both legs, where today 12 hours survive. `/run/log/journal` is volatile,
   so a reboot loses them either way. The alloc files have no such bound,
   and their lines carry no timestamp stage, so Alloy stamps them when it
   reads them. A node whose positions are lost therefore replays all its
   alloc files as fresh lines: OpenObserve accepts every one of them, and
   Loki takes duplicates.

   Alloy keeps each source's positions in a folder named after the
   component, such as a `positions.yml` under `loki.source.file.app`
   (spike:alloy-durable-positions/2). Adding an entry to `forward_to` leaves
   the component's name, and so its positions, alone. The build **MUST**
   keep the labels `loki.source.file "nomad_alloc"` and
   `loki.source.journal "journal"` as they are, and a test pins them: a
   renamed source starts with no positions and replays everything. With
   that, a full replay happens only when a node's `alloy_data` volume is
   lost. Its size is measured: ubuntu, the largest node, holds 631,408
   alloc lines (200 MB), and replaying them through the planned leg peaked
   OpenObserve at 999 MiB VmHWM against its 1024m limit, with no OOM, no
   failed send and every line found (spike:openobserve-logs/5). That run
   had no other load beside it and Alloy had no memory cap. The batch cap
   of 2,000 lines (Intent 2) matches the batches that run sent, so it keeps
   a replay to the measured shape; it does not lower the peak below 999
   MiB. No `otelcol.processor.memory_limiter` is added: Alloy's hard limit
   of `memory = 128` already bounds what it holds, at no config cost.
   Alloy surviving a full alloc-file replay at that limit is observed
   production behaviour for the Loki leg: every re-registration today
   replays all alloc files, and the two on 2026-12-09 OOM-killed Loki, not
   Alloy (the `alloy-durable-positions` plan, Intent and R3). Whether the
   OTLP leg's batches and queue fit in the same 128 MB during a replay was
   not measured: spike:openobserve-logs/5's Alloy had no limit and reached
   1,092 MiB.

7. **OpenObserve's memory goes from 1024 to 1536 MB.** Once logs land, a
   search over a day of them can OOM-kill OpenObserve, and that stops trace,
   metric and log ingest until Nomad restarts it. With 4.6M lines held under
   1024 MB, opening 13 log panels at once over 24 hours reached 983 MiB on
   the second open, and two tabs OOM-killed it
   (spike:openobserve-log-dashboards/4). So the `resources` block of
   `deployments/applications/services/openobserve.hcl` sets `memory = 1536`,
   the size MLflow held in this slot, and its `###` comment says why. At
   1536 MB the same day of lines held with no OOM and every query answered:
   24-hour opens peaked at 976, 985 and 1109 MiB, two tabs at 1123, a
   Logs-page search at 835, idle at 302 (spike:openobserve-logs/8). A second
   run peaked at 1028, 1022 and 1055, two tabs at 1237 and a Logs-page search
   at 936 (spike:openobserve-logs/9). OpenObserve sizes its memory cache and
   query pool from its limit, so the raise needs no `ZO_*` change. It also
   widens the margin R4 measured for a full alloc-file replay (999 MiB
   against 1024).

   orangepi4a had 680 MB of unallocated Nomad memory on 2026-12-09
   (spike:openobserve-infra-views/10), so the 512 MB raise leaves about 170
   MB spare. Right before the apply, the builder reads
   `nomad_client_unallocated_memory` for orangepi4a from live Prometheus, as
   that spike did, and stops if it is under 512 MB: Nomad would otherwise
   leave the new allocation unplaced while the old one is gone.

The outcome that shows it worked: a line a Nomad task writes and a line
journald logs on any node are found in OpenObserve's `nomad` and `journal`
streams, filtered by host and task or unit, and the line count per stream
over the first full day after the apply is within 1% of Loki's per source.

## Problems

- P1: Every log line goes only to Loki, because Alloy's two log sources forward to a single `loki.write`, so OpenObserve holds no logs and Loki cannot be retired
- P2: OpenObserve's 1024 MB cannot hold a search over a day of logs, so once logs land a 24-hour log search can OOM-kill it and stop all ingest

## Goals

- G1: Every line Alloy ships to Loki also reaches OpenObserve, into two streams with the same search fields, through an ingest-only credential, with Loki's writer unchanged
- G2: Searching or charting a day of logs in OpenObserve does not OOM-kill it

## Outcomes

### O1: Alloy ships alloc-file and journald lines to OpenObserve's `nomad` and `journal` streams beside Loki
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/alloy.hcl`, `cli/tests/test_alloy.py`
- checked by: `uv run --directory cli pytest cli/tests/test_alloy.py` (both sources still forward to the unchanged `loki.write.default`, each also forwards to an OpenObserve leg that names its stream, the leg authenticates with the token read from `secrets/openobserve_token`, never a literal, each exporter sets its `stream-name` header, each stream has an `otelcol.processor.batch` with `timeout = "5s"` between receiver and exporter, each batch sets `send_batch_max_size = 2000`, each exporter sets `retry_on_failure` `max_elapsed_time = "15m"` and `sending_queue` `queue_size = 1000`, `loki.write.default` is byte for byte as before, the journal source has `max_age = "1h"`, the sources keep the labels `loki.source.file "nomad_alloc"` and `loki.source.journal "journal"`, and the file source sets no `tail_from_end`); after the apply, a test line logged by a Nomad task and by `logger` on each node found in OpenObserve by host, no line in OpenObserve older than an hour before the apply, OpenObserve stopped for 10 minutes on one node's test with no test line lost, Alloy's memory per node recorded from Nomad stats, and the count per stream over the first full day after the apply within 1% of Loki's per source
- seen by: operator

### O2: The knowledge bundle and docs show logs going to OpenObserve beside Loki
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/components/observability-pipeline.md`, `.okf/components/openobserve.md`, `docs/how-to/ship-python-logs-to-loki.md`
- checked by: `kmctl check` and `just pre_commit`
- seen by: operator

### O3: OpenObserve's Nomad job reserves 1536 MB instead of 1024
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `deployments/applications/services/openobserve.hcl`, `cli/tests/test_openobserve.py`
- checked by: `uv run --directory cli pytest cli/tests/test_openobserve.py` (the `openobserve` task's `resources` sets `memory = 1536`); before the apply, orangepi4a's `nomad_client_unallocated_memory` read from live Prometheus at 512 MB or more; after the apply, the OpenObserve allocation running with 1536 MB and no OOM kill in its events
- seen by: operator

## Could invalidate this plan

- R1: Alloy v1.19.2 may have no way to deliver Loki-pipeline log entries to OpenObserve Enterprise v1.2.0 that keeps the labels as columns, puts each source in its own named stream and authenticates with the `o2oi_` ingestion token. Settled by spike:openobserve-logs/1: `otelcol.receiver.loki` into one `otelcol.exporter.otlphttp` per stream with a `stream-name` header and `otelcol.auth.basic` landed every line in `nomad` and `journal` with the labels as columns; `loki.write` to the Loki push endpoint ignores `stream-name`; a 401 or a 70 s outage left the Loki leg delivering every line.
- R2: Alloy batching to OpenObserve at 53 lines/s with the planned config could cost more OpenObserve memory or CPU than spike 2's direct `_json` load. Settled by spike:openobserve-logs/6: five Alloy v1.19.2 on the planned leg sharing 52.6 lines/s made 2.02 requests/s of 26.5 lines each, the same shape as spike 2, at a docker-stats median of 341 MiB (spike 2: 315) and 0.3% CPU; a 10-minute OpenObserve outage lost 0 of 82,662 lines with no duplicates, and the whole run peaked at 635 MiB in docker stats and 498 MiB VmHWM. Limits: local docker, no trace or metric load beside it, one run.
- R3: The apply could replay every alloc file and 12 hours of journald on all five nodes at once, because a re-registration loses Alloy's positions. That burst came within 100 MiB of OpenObserve's limit, and OpenObserve dropped every line older than 5 hours without an error (spike:openobserve-logs/3). Settled by the dependency on `alloy-durable-positions`, which keeps positions across a re-registration so the apply replays nothing. `tail_from_end` was rejected because it drops the first lines of every new or rotated alloc file (spike:openobserve-logs/4). A node that loses its positions later replays at most an hour of journald (`max_age = "1h"`, spike:openobserve-logs/4); its alloc-file replay is R4.
- R4: A node that loses its Alloy positions replays all its alloc files into OpenObserve as fresh lines, and the largest node's alloc logs may push OpenObserve past 1024 MiB. Settled by design: positions are kept per component name (spike:alloy-durable-positions/2) on the `alloy_data` volume that `alloy-durable-positions` adds, adding a `forward_to` entry does not rename a source, and the build MUST keep `loki.source.file "nomad_alloc"` and `loki.source.journal "journal"` unchanged, pinned by a test. A full replay then needs a node's `alloy_data` volume to be lost. Residual, measured: replaying ubuntu's 631,408 alloc lines through the planned leg peaked OpenObserve at 999 MiB VmHWM against 1024m, with no OOM and every line found (spike:openobserve-logs/5); `send_batch_max_size = 2000` keeps a replay to the about 2,000-line batches that run sent but does not lower that peak. Residual, observed: Alloy's hard limit is `memory = 128`, because Nomad memory oversubscription is off and `memory_max = 256` grants nothing (`.okf/nodes/orangepi4a.md`); every Alloy re-registration today replays all alloc files into Loki under that limit, and the 2026-12-09 replays OOM-killed Loki, not Alloy (`alloy-durable-positions` plan, Intent and R3), so Alloy survives a full replay with the Loki leg alone. Alloy also holds both legs within the 128 MB limit: under a hard 128 MiB cap it stayed up through 53 lines/s, a 10-minute OpenObserve outage and a full 631,408-line replay, with no OOM kill, no restart, 0 lines lost and a peak of 111 MiB anonymous memory, from the outage flush rather than the replay (spike:openobserve-logs/7; local docker, fake Loki endpoint, no CPU cap). Residual, unspiked: how much smaller OpenObserve's margin is with the steady load and traces beside the replay.
- R5: At 1536 MB, OpenObserve's memory may still creep with repeated 1-hour dashboard opens until it reaches its limit. Measured, not settled: 15 opens of 13 log panels at 1 hour, 90 s apart, peaked at 561 rising to 632 MiB, about 5 MiB per open, with anon flat at 397 to 487 MiB between opens and no plateau seen; if the climb stays linear the peaks reach 1380 MiB after about 135 more opens (spike:openobserve-logs/9; one run, about 23 minutes, local disk not S3, x86, invented data). Settled by spike:openobserve-logs/10 (exit 0): over 60 opens 60 s apart the highest peak per ten opens went 545, 605, 650, 680, 655, 696 MiB, opens 51-60 only 16 MiB above opens 31-40, and ten opens after 10 minutes idle peaked at 649, below that; 910 queries all 200, no OOM (one 82-minute run, local disk, x86, invented data).
