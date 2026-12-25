---
type: spike
title: Spike alloy-durable-positions/1
description: can several Nomad 2.0.4 dynamic host volumes named alloy_data (mkdir plugin) live on different nodes, does a system job with volume "alloy_data" { type = "host" source = "alloy_data" } claim each node's own volume, and what happens on a node without one?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:25:33+00:00'
slug: alloy-durable-positions
n: 1
outcome_written: true
---

# Spike alloy-durable-positions/1

can several Nomad 2.0.4 dynamic host volumes named alloy_data (mkdir plugin) live on different nodes, does a system job with volume "alloy_data" { type = "host" source = "alloy_data" } claim each node's own volume, and what happens on a node without one?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-adp/r1_volumes.py
```

## Outcome

Exit 0 on Nomad 2.0.4 (bootstrap pin `2.0.4-1`), three agents in docker (1 server+client, 2 clients), raw_exec driver. `nomad volume create` with `plugin_id = "mkdir"` and a `node_id` made two `alloy_data` volumes on two nodes, both `ready`. The system job with the plan's exact block `volume "alloy_data" { type = "host" source = "alloy_data" }` ran 2 allocs, and each volume listed only the alloc on its own node as its claim. On the third node, which had no volume, the job placed nothing and logged no failure (FailedTGAllocs null): the node is skipped quietly, so a node the plan forgets gets no Alloy at all, with no error.

Two catches. (1) A volume that offers only `access_mode = "single-node-single-writer"` does not match that job block (no access_mode given): 0 allocs, `missing compatible host volumes: 3`. The volume spec must offer `single-node-writer`, or the job must name the mode. (2) The mkdir plugin made the directory `root:root` with mode **0700** (`drwx------`), not the 0755 the plan assumes. R2 has to test that mode.

This settles R1 for scheduling and claims. Limit: raw_exec has no volume_mount, so the podman mount and the SELinux relabel were not tested here.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1_volumes.py`: a copy of `/tmp/claude-1000/spike-adp/r1_volumes.py`, which the command used
