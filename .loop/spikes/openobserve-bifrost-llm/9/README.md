---
type: spike
title: Spike openobserve-bifrost-llm/9
description: after otel-postgres took 128 MB on jetson-orin-nano (1027 MB left, minus the watcher's 32 MB), does o2-ai v1.2.0 with the plan's env still run a question and an AutoInvestigate under a hard 990 MiB cap, with no OOM kill?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T09:41:57+00:00'
slug: openobserve-bifrost-llm
n: 9
outcome_written: false
---

# Spike openobserve-bifrost-llm/9

after otel-postgres took 128 MB on jetson-orin-nano (1027 MB left, minus the watcher's 32 MB), does o2-ai v1.2.0 with the plan's env still run a question and an AutoInvestigate under a hard 990 MiB cap, with no OOM kill?

The command exited 0:

```
python3 -I /tmp/claude-1000/s/982613833943/scratchpad/o2ai-r134/o2ai_r134.py --cap 990 --cpu 1000 --env O2_OPENCODE_GUARD_BANNER_TIMEOUT=300
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/o2ai_r134.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/o2ai-r134/o2ai_r134.py`, which the command used
- `files/fakegw.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/o2ai-r134/fakegw.py`, which the command used
