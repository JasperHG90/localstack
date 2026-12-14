---
type: spike
title: Spike ov-memories-from-pushes/2
description: on OpenViking 0.5.6, does a session commit link a memory (MEMORY_FIELDS resource_refs) to a cited viking://user/jasper/resources URI that does not exist yet, and does a later recursive delete of that resource find and unlink the memory, as for a resource that existed before commit?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:47:10+00:00'
slug: ov-memories-from-pushes
n: 2
outcome_written: true
---

# Spike ov-memories-from-pushes/2

on OpenViking 0.5.6, does a session commit link a memory (MEMORY_FIELDS resource_refs) to a cited viking://user/jasper/resources URI that does not exist yet, and does a later recursive delete of that resource find and unlink the memory, as for a resource that existed before commit?

The command exited 1:

```
uv run python /tmp/claude-1000/s/325877320613/scratchpad/spike-r2/r2.py
```

## Outcome

Linking half answered; delete half failed on the wrong endpoint (exit 1 comes from the delete).
- Both sessions committed in about 33 s. Each wrote one entity memory that holds the cited URI as a markdown link and in `MEMORY_FIELDS.resource_refs` (`source: session.commit`). For the late case the resource did not exist at commit time (stat returned 404). OpenViking 0.5.6 links any cited `viking://user/.../resources/...` URI it finds in the memory text, whether or not the resource exists. This matches `sync_memory_resource_refs`, which matches on a regex and never checks the store.
- The deletes went to `DELETE /api/v1/resources`, which refuses anything outside `viking://resources/` with a 400 error. spike 4 reran the delete through `DELETE /api/v1/fs`.
- The late session's commit also updated 2 memories that already existed and have nothing to do with the spike. The early session's commit only added its own memory.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2.py`: a copy of `/tmp/claude-1000/s/325877320613/scratchpad/spike-r2/r2.py`, which the command used
