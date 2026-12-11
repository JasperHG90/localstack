---
type: spike
title: Spike nomad-log-job-label/2
description: does loki.enrich in Alloy v1.19.2 (experimental) pass unmatched lines without delay, carry nomad_job through otelcol.receiver.loki into OTLP attributes, and leave loki.source.file positions (key and offset) unchanged so inserting it replays nothing?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:51:47+00:00'
slug: nomad-log-job-label
n: 2
outcome_written: false
---

# Spike nomad-log-job-label/2

does loki.enrich in Alloy v1.19.2 (experimental) pass unmatched lines without delay, carry nomad_job through otelcol.receiver.loki into OTLP attributes, and leave loki.source.file positions (key and offset) unchanged so inserting it replays nothing?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r4/r4_enrich.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r4_enrich.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r4/r4_enrich.py`, which the command used
