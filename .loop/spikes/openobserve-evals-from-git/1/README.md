---
type: spike
title: Spike openobserve-evals-from-git/1
description: On OpenObserve Enterprise v1.2.0, do GET score_configs and scorers list one row per name after a version bump, does a second POST with an existing name get refused, and does PUT or a repeat activate on an active eval job keep it active?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:17:39+00:00'
slug: openobserve-evals-from-git
n: 1
outcome_written: true
---

# Spike openobserve-evals-from-git/1

On OpenObserve Enterprise v1.2.0, do GET score_configs and scorers list one row per name after a version bump, does a second POST with an existing name get refused, and does PUT or a repeat activate on an active eval job keep it active?

The command exited 1:

```
uv run --no-project python /tmp/claude-1000/s/490938932223/scratchpad/spike-r2/r2_adopt.py /tmp/claude-1000/s/490938932223/scratchpad/auth.cfg
```

## Outcome

First try at the R2 check; superseded by spike 3. It did not test version listing, because the PUT bodies were wrong: PUT /score_configs/{entityId} refused `dataType` with a 422, and PUT/DELETE /scorers/{id} with the row `id` gave 404 (they take `entityId`). It did show: a second POST with an existing name gets 409 for score configs and scorers, but creates a duplicate `draft` eval job. It also showed that PUT on an active job keeps it active, and that a repeat activate answers 400 while the job stays active (the exit 1 came from treating that 400 as a failure). The leftover scorer and score config were deleted by hand right after the run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_adopt.py`: a copy of `/tmp/claude-1000/s/490938932223/scratchpad/spike-r2/r2_adopt.py`, which the command used
