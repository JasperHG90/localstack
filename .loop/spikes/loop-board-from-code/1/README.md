---
type: spike
title: Spike loop-board-from-code/1
description: Can a token with only the project scope build a user-owned project from nothing, with board views whose columns are a chosen field?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-27T09:53:28+00:00'
slug: loop-board-from-code
n: 1
outcome_written: false
---

# Spike loop-board-from-code/1

Can a token with only the project scope build a user-owned project from nothing, with board views whose columns are a chosen field?

The command exited 0:

```
gh run view 52090822070 --repo JasperHG90/localstack --log | sed -E 's/^.*Z //' | grep -E '^(rest |after |graphql view|copied board|probe projects)' | cut -c1-200 | tee /dev/stderr | grep -q "after rest:.*'BOARD_LAYOUT', 'Stage'"
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/loop_board_sync.py`: a copy of `/home/vscode/workspace.worktrees/spike-loop-board/scripts/loop_board_sync.py`, which the command used
