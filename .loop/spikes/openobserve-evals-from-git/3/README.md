---
type: spike
title: Spike openobserve-evals-from-git/3
description: On OpenObserve Enterprise v1.2.0, do GET score_configs and scorers list one row per name after a version bump, does a second POST with an existing name get refused, and does PUT or a repeat activate on an active eval job keep it active?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:17:32+00:00'
slug: openobserve-evals-from-git
n: 3
outcome_written: true
---

# Spike openobserve-evals-from-git/3

On OpenObserve Enterprise v1.2.0, do GET score_configs and scorers list one row per name after a version bump, does a second POST with an existing name get refused, and does PUT or a repeat activate on an active eval job keep it active?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/490938932223/scratchpad/spike-r2/r2_adopt.py /tmp/claude-1000/s/490938932223/scratchpad/auth.cfg
```

## Outcome

Ran live on OpenObserve Enterprise v1.2.0 with throwaway `spike-r2-*` objects, all deleted afterwards (0 left in any list).

- GET /score_configs and /scorers list one row per name, the latest version: after a PUT bumped each to v2 (the scorer to v3), the list held 1 row with `version` 2 / 3 and the same `entityId`; older versions show only at GET /score_configs/{entityId}/versions. A script adopts by name and reads `entityId` and `version` from that row.
- A second POST with an existing name: score config and scorer answer 409 (no duplicate). Eval jobs answer 200 and create a duplicate in `draft`, so the script must never POST a job whose name exists.
- PUT /eval_jobs/{id} on an active job keeps it `active` (version 1 to 2, and an unchanged PUT bumps it again, to 3). POST activate on an already-active job answers 400 "Invalid status transition from 'active' to 'active'" and leaves it active: the script must activate only when status is not `active`.
- API shape the plan should note: PUT /score_configs/{entityId} refuses `dataType` (422, allowed: name, description, numericRange, categories, healthyThreshold); PUT and DELETE /scorers take the `entityId` (the row `id` gives 404). DELETE answers "deactivated", yet a new POST with a deleted name succeeds.

Settles R2: adoption by name works and PUT keeps a job active. The script's shape holds, with two guards: no POST for an existing job name, no activate on an active job. Spike 1 was the same check with wrong PUT bodies (failed before testing versions).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r2_adopt.py`: a copy of `/tmp/claude-1000/s/490938932223/scratchpad/spike-r2/r2_adopt.py`, which the command used
