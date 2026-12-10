---
type: spike
title: Spike openobserve-log-trace-links/1
description: does a trace_id label set by loki.process (stage.json + stage.labels) on Alloy v1.19.2's nomad_alloc path reach OpenObserve Enterprise v1.2.0 as a top-level trace_id column via otelcol.receiver.loki, leaving non-JSON lines and the fanned-out loki.write unchanged?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T05:51:46+00:00'
slug: openobserve-log-trace-links
n: 1
outcome_written: false
---

# Spike openobserve-log-trace-links/1

does a trace_id label set by loki.process (stage.json + stage.labels) on Alloy v1.19.2's nomad_alloc path reach OpenObserve Enterprise v1.2.0 as a top-level trace_id column via otelcol.receiver.loki, leaving non-JSON lines and the fanned-out loki.write unchanged?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logviews/tl_r2_process.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/tl_r2_process.py`: a copy of `/tmp/claude-1000/spike-logviews/tl_r2_process.py`, which the command used
- `files/fake_loki.py`: a copy of `/tmp/claude-1000/spike-logviews/fake_loki.py`, which the command used
- `files/logviews.py`: a copy of `/tmp/claude-1000/spike-logviews/logviews.py`, which the command used
- `files/common.py`: a copy of `/home/vscode/workspace/.loop/spikes/openobserve-logs/7/files/common.py`, which the command used
