---
type: spike
title: Spike openobserve-infra-views/10
description: Does every Nomad node have at least 128 MB unallocated memory for the collector job (nomad_client_unallocated_memory from live Prometheus)?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:39:07+00:00'
slug: openobserve-infra-views
n: 10
outcome_written: true
---

# Spike openobserve-infra-views/10

Does every Nomad node have at least 128 MB unallocated memory for the collector job (nomad_client_unallocated_memory from live Prometheus)?

The command exited 0:

```
python3 -I /tmp/claude-1000/spike-infra-room/room.py
```

## Outcome

Exit 0 on 2026-12-09: all five nodes have at least 128 MB unallocated Nomad memory, read from `nomad_client_unallocated_memory` on live Prometheus (the Nomad session token cannot read nodes, so Prometheus is the source). firebat 9243, jetson-orin-nano 1283, orangepi4a 680, radxa-dragon-q6a 534, ubuntu 136 MB. ubuntu is the tight one: after the collector's 128 MB it has 8 MB left, so any later job that needs room on ubuntu must find it elsewhere. Settles R4's placement question for today; the builder reruns this query right before the apply and stops if any node is under 128.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/room.py`: a copy of `/tmp/claude-1000/spike-infra-room/room.py`, which the command used
