---
type: spike
title: Spike openobserve-infra-views/9
description: does the contrib 0.166.0 hostmetrics collector run 10 minutes under a hard 128 MiB cap (no swap) with GOMEMLIMIT=100MiB and memory_limiter 100/20, without OOM kill or restart, and still deliver the six streams and Hosts list?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:32:35+00:00'
slug: openobserve-infra-views
n: 9
outcome_written: false
---

# Spike openobserve-infra-views/9

does the contrib 0.166.0 hostmetrics collector run 10 minutes under a hard 128 MiB cap (no swap) with GOMEMLIMIT=100MiB and memory_limiter 100/20, without OOM kill or restart, and still deliver the six streams and Hosts list?

The command exited 0:

```
uv run python -I /tmp/claude-1000/spike-infra-cap/capped.py 128
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/capped.py`: a copy of `/tmp/claude-1000/spike-infra-cap/capped.py`, which the command used
