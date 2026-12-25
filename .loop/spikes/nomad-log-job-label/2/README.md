---
type: spike
title: Spike nomad-log-job-label/2
description: does loki.enrich in Alloy v1.19.2 (experimental) pass unmatched lines without delay, carry nomad_job through otelcol.receiver.loki into OTLP attributes, and leave loki.source.file positions (key and offset) unchanged so inserting it replays nothing?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:51:58+00:00'
slug: nomad-log-job-label
n: 2
outcome_written: true
---

# Spike nomad-log-job-label/2

does loki.enrich in Alloy v1.19.2 (experimental) pass unmatched lines without delay, carry nomad_job through otelcol.receiver.loki into OTLP attributes, and leave loki.source.file positions (key and offset) unchanged so inserting it replays nothing?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r4/r4_enrich.py
```

## Outcome

Exit 0: all 8 checks passed on docker `grafana/alloy:v1.19.2` with `--stability.level=experimental`, using the real `nomad_alloc` glob and relabel rules and two invented allocs (one in the fake target list, one not). (1) Unmatched lines passed through `loki.enrich` with no `nomad_job`. A matched and an unmatched line appended at the same moment both showed up 1.6 s later, so the unmatched one was not delayed. (2) `otelcol.receiver.loki` turned `nomad_job` into an OTLP attribute (`nomad_job: invented-job`, also listed in `loki.attribute.labels`) on matched lines only. (3) Restarting with `loki.enrich` inserted after `loki.source.file` re-sent 0 of the 6 earlier lines. positions.yml kept both keys unchanged (path plus `{alloc_id, host, job, task}`), and each offset moved from 54 to 108, the file size. So inserting the enrich step leaves the file targets and positions alone.

Settles R4, and backs R2's claim that the targets and positions do not change. Limits: one run. `loki.echo` stood in for `loki.write`, and `otelcol.exporter.debug` for the OTLP exporter and OpenObserve. The `loki.process.nomad_trace_id` stage was left out. A static `discovery.relabel` list stood in for `discovery.docker`. Latency was measured by polling `docker logs` every 0.2 s.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_enrich.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r4/r4_enrich.py`, which the command used
