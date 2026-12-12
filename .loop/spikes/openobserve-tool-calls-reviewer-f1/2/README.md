---
type: spike
title: Spike openobserve-tool-calls-reviewer-f1/2
description: Does a PUT to a function reach a running realtime traces pipeline that already uses it, and how soon?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T11:26:15+00:00'
slug: openobserve-tool-calls-reviewer-f1
n: 2
outcome_written: true
---

# Spike openobserve-tool-calls-reviewer-f1/2

Does a PUT to a function reach a running realtime traces pipeline that already uses it, and how soon?

The command exited 0:

```
cd /tmp/claude-1000/s/982613833943/scratchpad/f1 && ./run.sh spike_update.py 2>&1 | grep -v '^20'
```

## Outcome

Outcome: on a local v1.2.0 container (production digest, invented spans), a realtime traces pipeline using function `probe` ran v1 for a span sent before the edit. After PUT /api/default/functions/probe with v2 (200), the very next span sent (0 s later) ran v2, with no change to the pipeline. Settles R2: the push's function PUT reaches the running pipeline at once.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_update.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/f1/spike_update.py`, which the command used
