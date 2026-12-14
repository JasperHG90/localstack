---
type: spike
title: Spike ov-memories-from-pushes/4
description: on OpenViking 0.5.6, does a recursive DELETE /api/v1/fs of a resource that was added after its memory linked it (vs one that existed before) report that memory in memory_cleanup and remove the link?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:47:15+00:00'
slug: ov-memories-from-pushes
n: 4
outcome_written: true
---

# Spike ov-memories-from-pushes/4

on OpenViking 0.5.6, does a recursive DELETE /api/v1/fs of a resource that was added after its memory linked it (vs one that existed before) report that memory in memory_cleanup and remove the link?

The command exited 0:

```
uv run python /tmp/claude-1000/s/325877320613/scratchpad/spike-r2/r2_delete.py
```

## Outcome

Settles R2 (exit 0). Spike 2 set up the state for this run. A recursive `DELETE /api/v1/fs` of each resource returned `memory_cleanup.status: success`. Its `memory_uris` listed that resource's memory, and afterwards the URI was gone from the memory's text and `resource_refs`. That held both for the resource added *after* its memory linked it (late_heron) and for the one that existed before (early_ibis). The memory itself was kept (`deleted_memory_uris: []`).
Together with spike 2: OpenViking 0.5.6 links a memory to whatever URI is cited, whether or not the resource exists yet, and cleanup on delete finds it later anyway. Sending a push before its files land does not lose the links, so waiting for the cited keys' delivery adds nothing for linking.
Limits: one run of each case, entities only, a single-file folder per resource. Each deletion commit runs on the shared `__openviking_resource_reason__` session, and one of the two also updated an unrelated memory. After the recursive delete, empty folders stayed behind (known behavior), so the spike folder still lists as an empty dir.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_delete.py`: a copy of `/tmp/claude-1000/s/325877320613/scratchpad/spike-r2/r2_delete.py`, which the command used
