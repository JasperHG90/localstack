---
type: spike
title: Spike openobserve-tool-calls-reviewer-f1/1
description: Does to_string(null) in OpenObserve v1.2.0 VRL return "" (so ?? never falls back) or raise?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T11:26:12+00:00'
slug: openobserve-tool-calls-reviewer-f1
n: 1
outcome_written: true
---

# Spike openobserve-tool-calls-reviewer-f1/1

Does to_string(null) in OpenObserve v1.2.0 VRL return "" (so ?? never falls back) or raise?

The command exited 0:

```
cd /tmp/claude-1000/s/982613833943/scratchpad/f1 && ./run.sh spike_vrl.py 2>&1 | grep -v '^20'
```

## Outcome

Outcome: `to_string(.missing) ?? "fallback"` gives "" in OpenObserve v1.2.0 VRL (production digest, local docker, functions test API, invented event). to_string(null) does not raise, so the `?? "tool"` fallback in tool_call.vrl never fires. Settles R1: the finding holds; the fix must test for an empty string.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_vrl.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/f1/spike_vrl.py`, which the command used
- `files/run.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/f1/run.sh`, which the command used
- `files/spike_pipeline.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/f1/spike_pipeline.py`, which the command used
