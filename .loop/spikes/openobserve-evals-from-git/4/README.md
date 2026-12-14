---
type: spike
title: Spike openobserve-evals-from-git/4
description: On OpenObserve Enterprise v1.2.0, does an identical PUT of a score config, scorer or eval job bump its version, does GET return the create fields comparably, and how does a real score config change propagate to the scorer and eval job?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:17:36+00:00'
slug: openobserve-evals-from-git
n: 4
outcome_written: true
---

# Spike openobserve-evals-from-git/4

On OpenObserve Enterprise v1.2.0, does an identical PUT of a score config, scorer or eval job bump its version, does GET return the create fields comparably, and how does a real score config change propagate to the scorer and eval job?

The command exited 1:

```
uv run python /tmp/claude-1000/s/490938932223/scratchpad/spike-r1/r1.py
```

## Outcome

Exit 1 means the risk is real: every PUT bumps the version, even when the body has not changed. On throwaway `spike-r1-*` objects, an identical PUT took the score config from v1 to v2 with a new `id`, the scorer from v1 to v2 with a new `id`, and the eval job from v1 to v2 (its `id` stayed the same). GET lists one active row per name, and its `id` is the latest version's. `entityId` stays fixed. GET does return the create fields in a form a script can compare:
- Score config and eval job: equal to the create body, field for field.
- Scorer: GET flattens the body, so `scorer.type` comes back as `scorerType`, and `template`, `producesScoreConfig*` and `params` sit at the top level. Once mapped back, it is equal to the create body.

So compare-before-PUT is both workable and required.

Following a real change through: a score config PUT (to v3) leaves the scorer pinned at `producesScoreConfigVersion` 1. A scorer PUT with `producesScoreConfigVersion` 3 re-points it. The eval job holds only scorer `entityId`s, never a scorer version, so it did not change when the scorer moved to v3 and then v4. No job re-PUT is needed.

API quirks the script must follow:
- The score config PUT refuses `dataType` (422).
- Scorer PUT and DELETE take the `entityId`. The row `id` gives 404.
- DELETE deactivates the object, and GET then hides it.

This settles R1: the plan's compare-before-PUT holds, and a change follows score config, then scorer, with no job step. Not measured: whether the scorer's runtime scoring uses the latest scorer version (nothing was scored, because the job matched no spans and stayed in draft).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1.py`: a copy of `/tmp/claude-1000/s/490938932223/scratchpad/spike-r1/r1.py`, which the command used
