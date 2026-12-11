---
type: spike
title: Spike nomad-log-job-label/13
description: Has Alloy been OOM-killed at 128 MB in the last 7 days, how much memory does its Go runtime hold, and how much anonymous memory does the poller need for a 300-alloc response under a 16 MB limit?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:40:51+00:00'
slug: nomad-log-job-label
n: 13
outcome_written: true
---

# Spike nomad-log-job-label/13

Has Alloy been OOM-killed at 128 MB in the last 7 days, how much memory does its Go runtime hold, and how much anonymous memory does the poller need for a 300-alloc response under a 16 MB limit?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/live/spike13/memory_evidence.sh
```

## Outcome

Exit 0, but its poller half is wrong and superseded by spike:nomad-log-job-label/14: the process match picked the shell running the loop (RssAnon 84 kB), not the poller. Its Alloy half matches spike 14: no kernel OOM kill of Alloy in 7 days on any node, and Alloy's Go heap in use was 35 to 66 MiB.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/memory_evidence.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike13/memory_evidence.sh`, which the command used
- `files/poller_memory.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/spike13/poller_memory.py`, which the command used
- `files/alloy_memory_peak.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/live/alloy_memory_peak.sh`, which the command used
