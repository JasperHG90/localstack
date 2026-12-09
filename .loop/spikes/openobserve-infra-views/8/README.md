---
type: spike
title: Spike openobserve-infra-views/8
description: does the OpenObserve v1.2.0 Hosts page memory % (system_memory_utilization{state=used}) from the contrib 0.166.0 hostmetrics collector (uid 10001, host net, / ro at /hostfs) match the host's own used% within 3 points, with the six streams, Hosts list, filesystems, interfaces and 10-minute RSS still passing?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:18:32+00:00'
slug: openobserve-infra-views
n: 8
outcome_written: false
---

# Spike openobserve-infra-views/8

does the OpenObserve v1.2.0 Hosts page memory % (system_memory_utilization{state=used}) from the contrib 0.166.0 hostmetrics collector (uid 10001, host net, / ro at /hostfs) match the host's own used% within 3 points, with the six streams, Hosts list, filesystems, interfaces and 10-minute RSS still passing?

The command exited 0:

```
uv run python -I /tmp/claude-1000/spike-infra-q/r345_contrib.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r345_contrib.py`: a copy of `/tmp/claude-1000/spike-infra-q/r345_contrib.py`, which the command used
