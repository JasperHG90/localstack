---
type: spike
title: Spike mlflow-tracing/4
description: does any Nomad node have unreserved room for MLflow (768 MB memory, 500 MHz CPU; or a trimmed 512 MB)?
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T20:00:18+00:00'
slug: mlflow-tracing
n: 4
outcome_written: true
---

# Spike mlflow-tracing/4

does any Nomad node have unreserved room for MLflow (768 MB memory, 500 MHz CPU; or a trimmed 512 MB)?

The command exited 2:

```
/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r3/node_room.sh
```

## Outcome

Could not answer: the session's Nomad token (`deploy` policy) gets HTTP 403 on `/v1/nodes`, so node totals and reservations are unreadable; exit 2 means "unanswered", not "no room".
What it did show, from `/v1/allocations` (read-job): allocated memory / CPU per node is firebat 6528 MB / 3100 MHz (4 allocs), jetson-orin-nano 6080 MB / 4600 MHz (3), orangepi4a 1312 MB / 1700 MHz (4), radxa-dragon-q6a 6592 MB / 14650 MHz (13), ubuntu 3136 MB / 3200 MHz (9).
orangepi4a carries by far the least memory, but without its total this rules nothing in or out.
Minting the read-only `nomad/creds/dash_read` token (node read) would answer it; the script needs only that token swapped in. Does not settle R3.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/node_room.sh`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r3/node_room.sh`, which the command used
