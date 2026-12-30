---
type: spike
title: Spike alerts-trigger-diagnosis/3
description: how long does OpenObserve Enterprise v1.2.0 wait for an alert destination that hangs, and do several hanging calls stop other alerts from reaching Telegram?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T10:34:59+00:00'
slug: alerts-trigger-diagnosis
n: 3
outcome_written: true
---

# Spike alerts-trigger-diagnosis/3

how long does OpenObserve Enterprise v1.2.0 wait for an alert destination that hangs, and do several hanging calls stop other alerts from reaching Telegram?

The command exited 0:

```
uv run python /tmp/claude-1000/s/475945622556/scratchpad/spike-r1/spike_slow.py
```

## Outcome

**OpenObserve showed no time limit of its own: it waited the full 900 s that the fake held its answer** (exit 0). The real limit is unknown, only that it is over 900 s.
- Destinations are called one after another in list order. With `["slow", "telegram"]`, Telegram got the alert at 905 s instead of 5 s. With `["telegram", "slow"]` it came at once. So Telegram must stay first.
- Nine hanging calls did not hold up another alert: one created while they hung reached Telegram 10 s later. More than nine was not tested.
- An alert whose call hangs is not evaluated again meanwhile (spike 2: `last_triggered_at` stood still), so its repeat and recovery would wait too. That last part is inferred, not observed.

Extra evidence for R1's point on slow answers. Spike 2 settles R1.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_slow.py`: a copy of `/tmp/claude-1000/s/475945622556/scratchpad/spike-r1/spike_slow.py`, which the command used
- `files/spike_r1.py`: a copy of `/tmp/claude-1000/s/475945622556/scratchpad/spike-r1/spike_r1.py`, which the command used
- `files/listener.py`: a copy of `/tmp/claude-1000/s/475945622556/scratchpad/spike-r1/listener.py`, which the command used
