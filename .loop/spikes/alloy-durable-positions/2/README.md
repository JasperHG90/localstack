---
type: spike
title: Spike alloy-durable-positions/2
description: which uid does grafana/alloy:v1.19.2 run as, can it write --storage.path on a root:root 0700 directory like the mkdir plugin makes, and do loki.source.file positions survive a stop and start?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T20:31:14+00:00'
slug: alloy-durable-positions
n: 2
outcome_written: true
---

# Spike alloy-durable-positions/2

which uid does grafana/alloy:v1.19.2 run as, can it write --storage.path on a root:root 0700 directory like the mkdir plugin makes, and do loki.source.file positions survive a stop and start?

The command exited 0:

```
uv run python /tmp/claude-1000/spike-adp/r2_alloy_positions.py
```

## Outcome

Exit 0, run with docker because podman is not installed. `grafana/alloy:v1.19.2` sets no `Config.User` and runs as uid 0 (root). The image does ship a uid-473 owner on `/var/lib/alloy`, but it does not run as that user. Alloy as root wrote `positions.yml` into a root:root **0700** directory (the mode spike 1 saw the mkdir plugin create) with 0 permission errors, so neither `user = "root"` nor `uid`/`gid` parameters are needed. Positions survived a stop and start: the offset was 155 = file size after run 1 and 245 after run 2. After the restart Alloy sent only the 3 lines appended while it was stopped, and none of the first 5 again.

Limits. (1) Docker named volume with `volume-nocopy` stands in for a podman bind mount, so the SELinux `selinuxlabel = "z"` relabel and rootless podman were not tested. That part of R2 is still open and needs a check on a cluster node. (2) The periodic save lagged: 15 s into each run the file held 31 and 185 (one line past the old offset). Only the shutdown save wrote the true offset, so a SIGKILL or OOM kill would replay the lines read since the last save. A graceful Nomad stop does not. Settles R2 for the uid and the 0700 directory, but not for SELinux or rootless podman.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_alloy_positions.py`: a copy of `/tmp/claude-1000/spike-adp/r2_alloy_positions.py`, which the command used
