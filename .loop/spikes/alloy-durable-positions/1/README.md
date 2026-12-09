---
type: spike
title: Spike alloy-durable-positions/1
description: can several Nomad 2.0.4 dynamic host volumes named alloy_data (mkdir plugin) live on different nodes, does a system job with volume "alloy_data" { type = "host" source = "alloy_data" } claim each node's own volume, and what happens on a node without one?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:25:23+00:00'
slug: alloy-durable-positions
n: 1
outcome_written: false
---

# Spike alloy-durable-positions/1

can several Nomad 2.0.4 dynamic host volumes named alloy_data (mkdir plugin) live on different nodes, does a system job with volume "alloy_data" { type = "host" source = "alloy_data" } claim each node's own volume, and what happens on a node without one?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-adp/r1_volumes.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1_volumes.py`: a copy of `/tmp/claude-1000/spike-adp/r1_volumes.py`, which the command used
