---
type: spike
title: Spike ov-sync-consumer-lock-scope/1
description: 'on OpenViking v0.5.6-3, which lock makes a write 409 during a sync burst: does a folder summary running after a write block other writes in that folder, or only a tree lock (reindex) or the same file''s own processing, and how do pool size and same-folder vs spread bursts change 409 counts and time?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-13T06:24:33+00:00'
slug: ov-sync-consumer-lock-scope
n: 1
outcome_written: false
---

# Spike ov-sync-consumer-lock-scope/1

on OpenViking v0.5.6-3, which lock makes a write 409 during a sync burst: does a folder summary running after a write block other writes in that folder, or only a tree lock (reindex) or the same file's own processing, and how do pool size and same-folder vs spread bursts change 409 counts and time?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/spike-ls/spike.sh
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-ls/spike.sh`, which the command used
- `files/drive.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-ls/drive.py`, which the command used
- `files/fake.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-ls/fake.py`, which the command used
- `files/mkconf.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-ls/mkconf.py`, which the command used
