---
type: spike
title: Spike nomad-alloc-logs-readable/1
description: is the 500/403 Permission denied from nomad alloc logs an ACL-only deny raised before any alloc log file is opened, or could client file mode also block it?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:23:56+00:00'
slug: nomad-alloc-logs-readable
n: 1
outcome_written: false
---

# Spike nomad-alloc-logs-readable/1

is the 500/403 Permission denied from nomad alloc logs an ACL-only deny raised before any alloc log file is opened, or could client file mode also block it?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/982613833943/scratchpad/spike/check_logs_deny.py
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_logs_deny.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike/check_logs_deny.py`, which the command used
