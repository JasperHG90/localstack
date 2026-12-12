---
type: spike
title: Spike alloy-persistent-journal/2
description: On radxa-dragon-q6a, with OpenObserve up (a local sink answering 200), how much anon memory does grafana/alloy:v1.19.2 under 192 MB and GOMEMLIMIT=163MiB peak at while replaying the last hour of the persistent journal through the job's journal leg?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T10:23:54+00:00'
slug: alloy-persistent-journal
n: 2
outcome_written: false
---

# Spike alloy-persistent-journal/2

On radxa-dragon-q6a, with OpenObserve up (a local sink answering 200), how much anon memory does grafana/alloy:v1.19.2 under 192 MB and GOMEMLIMIT=163MiB peak at while replaying the last hour of the persistent journal through the job's journal leg?

The command exited 0:

```
SINK=1 DUR=180 bash /tmp/claude-1000/s/982613833943/scratchpad/spike-r1/replay_memory.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/replay_memory.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r1/replay_memory.sh`, which the command used
