---
type: spike
title: Spike nomad-alloc-logs-readable/1
description: is the 500/403 Permission denied from nomad alloc logs an ACL-only deny raised before any alloc log file is opened, or could client file mode also block it?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:24:06+00:00'
slug: nomad-alloc-logs-readable
n: 1
outcome_written: true
---

# Spike nomad-alloc-logs-readable/1

is the 500/403 Permission denied from nomad alloc logs an ACL-only deny raised before any alloc log file is opened, or could client file mode also block it?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/982613833943/scratchpad/spike/check_logs_deny.py
```

## Outcome

With the session's deploy token, `nomad alloc logs -tail -n 1 <alloc> alloy` failed on 5 of 5 nodes. All 5 errors were the ACL sentinel `Permission denied` (capital P, no path): 500 from orangepi4a, jetson-orin-nano, radxa-dragon-q6a and ubuntu, and 403 from firebat. None was an OS `open <path>: permission denied`. `nomad alloc status` exited 0 on all 5 with the same token (read-job).
The Nomad v2.0.4 source explains both codes. The server's `FileSystem.logs` (nomad/client_fs_endpoint.go) checks `read-fs|read-logs` and denies with a nil code before it looks up the client node. command/agent/fs_endpoint.go turns a nil code into 500. When firebat's own agent serves the request, its client handler (client/fs_endpoint.go) denies with 403 before `logsImpl`, which opens the files. In both paths the deny comes before any file is opened. The packaged nomad.service runs the agent as `User=root`, and the repo's role adds only a network-wait drop-in, so file mode is unlikely to block the agent.
This settles risk 1 as far as this token can reach: nothing in these failures comes from file mode. It cannot prove that the post-grant read succeeds. That is left to the ticket's own check after apply. Limits: the run used one alloy alloc per node, and the script's policy probe printed "unknown" (the plan's own `nomad acl token self` reading shows `[deploy]`).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_logs_deny.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/check_logs_deny.py`, which the command used
