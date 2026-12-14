---
type: spike
title: Spike openobserve-evals-from-git/5
description: 'On OpenObserve, does compare-before-PUT work: does a GET row mapped back to the file shape equal the file body so a second run sends no PUT and keeps versions, and does a score config change plus scorer re-point leave the eval job untouched?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:19:36+00:00'
slug: openobserve-evals-from-git
n: 5
outcome_written: true
---

# Spike openobserve-evals-from-git/5

On OpenObserve, does compare-before-PUT work: does a GET row mapped back to the file shape equal the file body so a second run sends no PUT and keeps versions, and does a score config change plus scorer re-point leave the eval job untouched?

The command exited 1:

```
uv run python /tmp/claude-1000/s/490938932223/scratchpad/spike-r1b/r1b.py
```

## Outcome

Exit 1, but the check was too narrow, not the claim wrong. Dropping only the listed server fields left extra fields in the GET rows. The score config row has `categories` and `healthyThreshold` set to null. The scorer row has the derived `referenceBased` (false) and `variables` (["input", "output"], parsed from the template), plus a null `outputSchema`. So the compare reported "changed" for the score config and the scorer, while the eval job compared unchanged. Part (b) held: after a score config PUT (v1 to v2), a scorer PUT with `producesScoreConfigVersion` 2 re-pointed the scorer, and the eval job's GET did not change. Spike 6 is the corrected run.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1b.py`: a copy of `/tmp/claude-1000/s/490938932223/scratchpad/spike-r1b/r1b.py`, which the command used
