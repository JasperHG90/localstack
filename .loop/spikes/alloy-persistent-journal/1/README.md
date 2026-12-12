---
type: spike
title: Spike alloy-persistent-journal/1
description: On radxa-dragon-q6a, does grafana/alloy:v1.19.2 under a hard 192 MB limit with GOMEMLIMIT=163MiB replay the last hour of the persistent journal (no path, no cursor, max_age 1h) through the job's journal leg with the exporter down, without an OOM kill, and how much anon memory does it peak at?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T10:20:14+00:00'
slug: alloy-persistent-journal
n: 1
outcome_written: false
---

# Spike alloy-persistent-journal/1

On radxa-dragon-q6a, does grafana/alloy:v1.19.2 under a hard 192 MB limit with GOMEMLIMIT=163MiB replay the last hour of the persistent journal (no path, no cursor, max_age 1h) through the job's journal leg with the exporter down, without an OOM kill, and how much anon memory does it peak at?

The command exited 0:

```
DUR=240 bash /tmp/claude-1000/s/982613833943/scratchpad/spike-r1/replay_memory.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/replay_memory.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r1/replay_memory.sh`, which the command used
