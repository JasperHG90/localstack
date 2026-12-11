---
type: spike
title: Spike nomad-log-job-label/14
description: Has Alloy been OOM-killed at 128 MB in the last 7 days, how much memory does its Go runtime hold, and how much memory does the poller need for a 300-alloc response under a hard 16 MB limit with no swap?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:40:34+00:00'
slug: nomad-log-job-label
n: 14
outcome_written: false
---

# Spike nomad-log-job-label/14

Has Alloy been OOM-killed at 128 MB in the last 7 days, how much memory does its Go runtime hold, and how much memory does the poller need for a 300-alloc response under a hard 16 MB limit with no swap?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/live/spike13/memory_evidence.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/memory_evidence.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike13/memory_evidence.sh`, which the command used
- `files/poller_memory.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike13/poller_memory.py`, which the command used
- `files/alloy_memory_peak.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/alloy_memory_peak.sh`, which the command used
