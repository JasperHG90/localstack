---
type: spike
title: Spike openobserve-logs/7
description: does Alloy v1.19.2 with both legs (loki.write plus otelcol.receiver.loki -> batch 5s/max 2000 -> otlphttp retry 15m queue 1000) stay up under a hard 128 MiB cap at 53 lines/s, through a 10-minute OpenObserve outage, and through a full 631,408-line alloc replay, and what is the smallest cap that does?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T21:27:13+00:00'
slug: openobserve-logs
n: 7
outcome_written: false
---

# Spike openobserve-logs/7

does Alloy v1.19.2 with both legs (loki.write plus otelcol.receiver.loki -> batch 5s/max 2000 -> otlphttp retry 15m queue 1000) stay up under a hard 128 MiB cap at 53 lines/s, through a 10-minute OpenObserve outage, and through a full 631,408-line alloc replay, and what is the smallest cap that does?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logs-cap/cap_test.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/cap_test.py`: a copy of `/tmp/claude-1000/spike-logs-cap/cap_test.py`, which the command used
- `files/alloyleg.py`: a copy of `/tmp/claude-1000/spike-logs-cap/alloyleg.py`, which the command used
- `files/loadgen.py`: a copy of `/tmp/claude-1000/spike-logs-cap/loadgen.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/spike-logs-cap/common.py`, which the command used
