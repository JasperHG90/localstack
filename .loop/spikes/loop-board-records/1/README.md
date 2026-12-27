---
type: spike
title: Spike loop-board-records/1
description: Can an issue body listing every record be built for all tickets on the real ledger, packed ones included, within GitHub's length limit, with no dead file links and without the operator's email?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-27T18:19:54+00:00'
slug: loop-board-records
n: 1
outcome_written: false
---

# Spike loop-board-records/1

Can an issue body listing every record be built for all tickets on the real ledger, packed ones included, within GitHub's length limit, with no dead file links and without the operator's email?

The command exited 0:

```
S=/tmp/claude-1000/s/467835705317/scratchpad/records; uv run -q --project cli python $S/render.py $S/spk $S/ledger && uv run -q --project cli python $S/probe.py $S/spk $S/ledger
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/render.py`: a copy of `/tmp/claude-1000/s/467835705317/scratchpad/records/render.py`, which the command used
- `files/probe.py`: a copy of `/tmp/claude-1000/s/467835705317/scratchpad/records/probe.py`, which the command used
- `files/loop_board_sync.py`: a copy of `/tmp/claude-1000/s/467835705317/scratchpad/records/loop_board_sync.py`, which the command used
