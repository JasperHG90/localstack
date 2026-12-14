---
type: spike
title: Spike openobserve-evals-from-git/6
description: 'On OpenObserve, does compare-before-PUT work once null fields and the scorer''s derived referenceBased/variables are dropped: a second run sends no PUT and keeps versions, and a score config change plus scorer re-point leaves the eval job untouched?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:19:39+00:00'
slug: openobserve-evals-from-git
n: 6
outcome_written: true
---

# Spike openobserve-evals-from-git/6

On OpenObserve, does compare-before-PUT work once null fields and the scorer's derived referenceBased/variables are dropped: a second run sends no PUT and keeps versions, and a score config change plus scorer re-point leaves the eval job untouched?

The command exited 0:

```
uv run python /tmp/claude-1000/s/490938932223/scratchpad/spike-r1b/r1c.py
```

## Outcome

Exit 0: compare-before-PUT works on throwaway `spike-r1b-*` objects. The mapping takes each GET row back to the file's shape. It drops the server fields (id, entityId, version, timestamps, status, health, pipelineId, orgId, isActive), counts a null field as absent (`categories`/`healthyThreshold` on score configs, `outputSchema` on scorers, `traceConfig`/`sessionConfig` on jobs) and drops the scorer's derived `referenceBased` and `variables`. For the scorer it also lifts `scorerType` and the template, producesScoreConfig* and params fields into `scorer{}`.
- (a) On a second run all three objects compared "unchanged". No PUT was sent, and every object stayed at version 1.
- (b) The compare caught a real score config change (description). That PUT took the score config to v2. The compare then caught the scorer's stale `producesScoreConfigVersion`, and a scorer PUT set it to 2. The eval job's GET row stayed the same, byte for byte, at v1. A third run compared all three as unchanged.
This settles R1, as long as the mapping keeps those null and derived-field rules (spike 5 failed without them). Limits: one object of each kind, a numeric score config, an llm_judge scorer and a draft job. Categorical configs and other scorer types were not tried.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r1c.py`: a copy of `/tmp/claude-1000/s/490938932223/scratchpad/spike-r1b/r1c.py`, which the command used
