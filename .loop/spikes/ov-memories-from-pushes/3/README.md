---
type: spike
title: Spike ov-memories-from-pushes/3
description: on OpenViking 0.5.6, does a recursive delete of a resource that was added after its memory linked it (vs one that existed before) report that memory in memory_cleanup and remove the link?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:47:13+00:00'
slug: ov-memories-from-pushes
n: 3
outcome_written: true
---

# Spike ov-memories-from-pushes/3

on OpenViking 0.5.6, does a recursive delete of a resource that was added after its memory linked it (vs one that existed before) report that memory in memory_cleanup and remove the link?

The command exited 1:

```
uv run python /tmp/claude-1000/s/325877320613/scratchpad/spike-r2/r2_delete.py
```

## Outcome

Wrong endpoint. `DELETE /api/v1/resources?uri=viking://user/jasper/resources/...` returns 400 INVALID_ARGUMENT "Only children of viking://resources/ are allowed for this operation", so nothing was deleted and no memory_cleanup ran. To delete user-space resources, use `DELETE /api/v1/fs?recursive=true`, as spike 4 does. This run does not answer risk 2.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_delete.py`: a copy of `/tmp/claude-1000/s/325877320613/scratchpad/spike-r2/r2_delete.py`, which the command used
