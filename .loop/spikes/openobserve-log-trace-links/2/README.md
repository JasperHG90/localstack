---
type: spike
title: Spike openobserve-log-trace-links/2
description: does OpenObserve Enterprise v1.2.0's log view link a nomad row's trace_id column to its trace in the default traces stream, and which setting does it need?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:07:52+00:00'
slug: openobserve-log-trace-links
n: 2
outcome_written: false
---

# Spike openobserve-log-trace-links/2

does OpenObserve Enterprise v1.2.0's log view link a nomad row's trace_id column to its trace in the default traces stream, and which setting does it need?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-logviews/tl_r1_link.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/tl_r1_link.py`: a copy of `/tmp/claude-1000/spike-logviews/tl_r1_link.py`, which the command used
- `files/logviews.py`: a copy of `/tmp/claude-1000/spike-logviews/logviews.py`, which the command used
- `files/common.py`: a copy of `/home/vscode/workspace/.loop/spikes/openobserve-logs/7/files/common.py`, which the command used
